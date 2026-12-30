"""Build deterministic, private photographic translations of the factory library."""
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
import sys
import uuid
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from filmlab import stocks

OUT = ROOT / 'build/private-photo'
NS = {'x': 'adobe:ns:meta/', 'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
      'crs': 'http://ns.adobe.com/camera-raw-settings/1.0/'}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)


def tag(prefix, local):
    return '{' + NS[prefix] + '}' + local


def group(look):
    category = look['category'].lower()
    if look['mono']:
        return 'Monochrome'
    for token, name in [('neutral', 'Neutral'), ('editorial', 'Editorial'), ('fashion', 'Editorial'),
                        ('contemporary', 'Cinematic'), ('experimental', 'Cinematic')]:
        if token in category:
            return name
    return 'Film Inspired'


def bounded(value, lo=-100, hi=100):
    return max(lo, min(hi, round(value)))


def translate(p):
    if not all(math.isfinite(p[k]) for k in
               ('contrast','saturation','grain','halation','diffusion','bleach','warmth')):
        raise ValueError('Nonfinite factory parameter')
    return dict(contrast=bounded(105*(p['contrast']-1)+20*p['bleach'], -45, 45),
                saturation=bounded(90*(p['saturation']-1)-35*p['bleach']),
                soft=bounded(45*p['diffusion']+12*p['halation'], 0, 30),
                tint=bounded(100*p['warmth'], -20, 20),
                grain=bounded(p['grain']*95, 0, 85))


def encode(root):
    ET.indent(root)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def adobe(look, a, identifier, profile):
    root = ET.Element(tag('x','xmpmeta'))
    rdf = ET.SubElement(root, tag('rdf','RDF'))
    d = ET.SubElement(rdf, tag('rdf','Description'), {tag('rdf','about'): ''})
    fields = dict(PresetType='Look' if profile else 'Normal', UUID=identifier.hex.upper(),
                  SupportsAmount=str(profile), SupportsColor='True', SupportsMonochrome='False',
                  SupportsHighDynamicRange='False', SupportsNormalDynamicRange='True',
                  SupportsSceneReferred='True', SupportsOutputReferred='True',
                  Version='14.0', ProcessVersion='11.0', ConvertToGrayscale=str(look['mono']),
                  HasSettings='True', CameraModelRestriction='', Cluster='CHROMA')
    if profile:
        fields.update(ToneCurveName2012='Custom')
        # Endpoint-preserving S curve. A profile leaves the user grain sliders alone.
        for channel, offset in [('',0),('Red',a['tint']),('Green',0),('Blue',-a['tint'])]:
            seq = ET.SubElement(ET.SubElement(d, tag('crs','ToneCurvePV2012'+channel)), tag('rdf','Seq'))
            for x in (0,64,128,192,255):
                t = x/255
                dy = (a['contrast']*(2*t-1) if not channel else offset)*4*t*(1-t)
                ET.SubElement(seq, tag('rdf','li')).text = f'{x}, {bounded(x+dy,0,255)}'
    else:
        fields.update(Contrast2012=a['contrast'], Clarity2012=-a['soft'],
                      GrainAmount=a['grain'], GrainSize=25, GrainFrequency=50,
                      SplitToningHighlightHue=40 if a['tint'] >= 0 else 215,
                      SplitToningHighlightSaturation=abs(a['tint']))
    if not look['mono']:
        fields['Saturation'] = a['saturation']
    for key, value in fields.items():
        d.set(tag('crs',key), str(value))
    for key, value in [('Name','CHROMA '+look['name']+(' Profile' if profile else '')),
                       ('Group','CHROMA '+group(look))]:
        alt = ET.SubElement(ET.SubElement(d, tag('crs',key)), tag('rdf','Alt'))
        ET.SubElement(alt, tag('rdf','li'), {'{http://www.w3.org/XML/1998/namespace}lang':'x-default'}).text = value
    return encode(root)


def capture(look, a, identifier, preset):
    root = ET.Element('SL', Engine='1300')
    fields = dict(Name='CHROMA '+look['name']+(' Grain' if preset else ''),
                  StyleSource='Film Grain' if preset else 'Styles', UUID=str(identifier).upper(),
                  FilmGrainType=1, FilmGrainAmount=a['grain'], FilmGrainGranularity=35)
    if not preset:
        fields.update(Contrast=a['contrast'], Clarity=-a['soft'], ClarityMethod=3,
                      BwEnabled=int(look['mono']))
        if not look['mono']:
            fields['Saturation'] = a['saturation']
    for key,value in sorted(fields.items()):
        ET.SubElement(root,'E',K=key,V=str(value))
    return encode(root)


def archive(files):
    data = io.BytesIO()
    with ZipFile(data,'w') as z:
        for name,content in sorted(files.items()):
            z.writestr(ZipInfo(name),content,compress_type=ZIP_DEFLATED)
    with ZipFile(data) as z:
        if z.testzip() or len(z.namelist()) != len(files):
            raise ValueError('Archive verification failed')
    return data.getvalue()


def verify(blob, identifier, kind):
    r = ET.fromstring(blob)
    if kind.startswith('Lightroom'):
        d = r.find('./rdf:RDF/rdf:Description', NS)
        if d.get(tag('crs','UUID')) != identifier.hex.upper() or d.get(tag('crs','PresetType')) != ('Look' if kind.endswith('Profiles') else 'Normal'):
            raise ValueError(kind)
        for seq in d.findall('.//rdf:Seq',NS):
            y = [int(x.text.split(',')[1]) for x in seq]
            if len(y)!=5 or y != sorted(y) or y[0]!=0 or y[-1]!=255:
                raise ValueError('Invalid profile curve')
    else:
        fields = {e.get('K'):e.get('V') for e in r}
        if r.tag != 'SL' or fields['UUID'] != str(identifier).upper() or fields['StyleSource'] != ('Styles' if kind.endswith('Styles') else 'Film Grain'):
            raise ValueError(kind)
    if any(key in blob for key in (b'Exposure',b'WhiteBalance',b'Temperature',b'ICCProfile')):
        raise ValueError('Unexpected camera setting')


README = """CHROMA private photographic collection
For SDR colour originals. Keep these packages private. Host import and RAW rendering are unverified.

Lightroom Classic or Lightroom desktop
Extract the outer ZIP. In Develop > Presets > + > Import Presets (desktop Lightroom > File > Import Profiles & Presets), choose the Lightroom Presets ZIP. Import the separate Profiles ZIP the same way if desired. Find the profiles in the Profile Browser. Use one or the other to avoid doubling contrast. Profiles use custom tone and channel curves without a camera-specific table. Presets use editable sliders including grain and highlight tint.

Capture One desktop
Extract the Styles ZIP and import the .costyle files through Styles and Presets > Import Styles. For optional grain alone, extract the Grain Presets ZIP and import the .copreset files through the Film Grain tool's preset menu. Keep category folders for browsing. Grain is already included in the styles. Identical grain presets share one file. See manifest.json for each look’s grain preset. Stock names describe recipe provenance, not camera profiles.

These are creative translations of CHROMA, with contrast and saturation shaped by silver retention. Clarity approximates softness in the presets and styles. Capture One omits print tint. Film spectra, optical effects and grain do not match Resolve. Exposure and white balance remain untouched. Check skin, highlights and neutrality on a duplicate RAW variant before batch use. Disable automatic corrections while comparing and confirm the grain-only preset changes only Film Grain.
"""


def main():
    src = (ROOT/'factory/looks.json').read_bytes()
    factory = json.loads(src)
    if factory['schema'] != 'chroma.factory/1':
        raise ValueError('Unknown factory schema')
    looks = factory['looks']
    if not looks or len({l['id'] for l in looks}) != len(looks):
        raise ValueError('Missing or duplicate looks')
    OUT.mkdir(parents=True,exist_ok=True)
    catalogue = {}
    for look in looks:
        stock = look['dependencies']['stock']
        if 'still' in stock:
            valid = stock['still'] in stocks.STILLS
        else:
            valid = stock['negative'] in stocks.NEGATIVE and stock['print'] in stocks.PRINT
        if not valid:
            raise ValueError(f'Unknown factory stock {stock}')
        catalogue[look['id']] = dict(name=look['name'], group=group(look), stock=stock,
                                     adjustments=translate(look['parameters']), assets={})
    files = {'README.txt':README.encode()}
    grain_ids = {}
    total = 0
    for kind,ext,writer,flag in [('Lightroom Presets','xmp',adobe,False),
                                 ('Lightroom Profiles','xmp',adobe,True),
                                 ('Capture One Styles','costyle',capture,False),
                                 ('Capture One Grain Presets','copreset',capture,True)]:
        assets = {}
        for look in looks:
            uid = uuid.uuid5(uuid.NAMESPACE_URL,'chroma/photo/'+kind+'/'+look['id'])
            entry = catalogue[look['id']]
            adjustments = entry['adjustments']
            if kind == 'Capture One Grain Presets':
                # Only amount varies in the grain-only tool. Keep first-issued UUIDs.
                owner = grain_ids.setdefault(adjustments['grain'], look['id'])
                if owner != look['id']:
                    entry['assets'][kind] = catalogue[owner]['assets'][kind]
                    continue
            data = writer(look,adjustments,uid,flag)
            verify(data,uid,kind)
            name = re.sub(r'[^A-Za-z0-9 _-]','_',look['name'])
            path = f"{group(look)}/CHROMA {name}.{ext}"
            if path in assets:
                raise ValueError('Filename collision')
            assets[path] = data
            entry['assets'][kind] = dict(path=path, uuid=str(uid), sha256=sha256(data).hexdigest())
        total += len(assets)
        files[kind+'.zip'] = archive(assets)
    manifest = dict(translation='Creative adjustments only. Native stock curves and dye-transfer models are unavailable.',
                    source_process_modes={look['id']: look['dependencies']['processingMode']
                                          for look in looks if 'processingMode' in look['dependencies']},
                    engine=factory['engine'], factory_schema=factory['schema'],
                    factory_sha256=sha256(src).hexdigest(), looks=len(looks),
                    groups=sorted(set(map(group,looks))), xml_verified=total, catalogue=catalogue,
                    host_import='pending', raw_validation='pending')
    files['manifest.json'] = (json.dumps(manifest,indent=2)+'\n').encode()
    for name,body in files.items():
        (OUT/name).write_bytes(body)
    files['CHROMA-Private-Photography.zip'] = archive(files)
    (OUT/'CHROMA-Private-Photography.zip').write_bytes(files['CHROMA-Private-Photography.zip'])
    (OUT/'SHA256SUMS.txt').write_text(''.join(f'{sha256(v).hexdigest()}  {k}\n' for k,v in sorted(files.items())))
    print({k: v for k, v in manifest.items() if k != "catalogue"})


if __name__ == '__main__':
    main()
