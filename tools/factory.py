"""Compile the append-only Studio factory menu. Existing preset menu stays intact."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
fields = 'contrast saturation grain halation diffusion bleach warmth shoulder shadows density'.split()
families = ['Photochemical cinema','Contemporary cinema','Historical processes','Editorial and fashion','Photographic rendering','Monochrome','Experimental','Neutral foundations']
# Family, title, existing look dependency, then values in fields order.
recipes = [
 (0,'Arc Light','vision3-500t-2383',1.06,.98,.17,.21,.02,0,.025,.28,.09,.01),
 (0,'Summer Reel','vision3-250d-2393',1.09,1.04,.12,.13,.015,0,.045,.32,.08,.02),
 (1,'Glass Station','eterna-3513',1.08,.84,.07,.07,0,.06,-.04,.18,.14,0),
 (1,'Open Window','z-look-10-daylight-2383',.97,.96,.06,.08,.04,0,.01,.41,.16,-.01),
 (2,'Dye Theatre','z-look-12-eterna-chrome',1.13,1.14,.1,.12,.01,0,.025,.35,.04,.035),
 (2,'Retained Silver','vision3-500t-3510',1.04,.89,.21,.1,0,.38,-.015,.29,.16,0),
 (3,'Silk Paper','portra-soft',.94,.88,.08,.15,.07,0,.03,.44,.18,-.025),
 (3,'Flash Red','ektar-punch',1.14,1.09,.1,.05,0,0,.015,.22,.04,.025),
 (4,'Sunday Album','gold-200-warm',1.02,.97,.24,.14,.03,0,.06,.25,.13,.01),
 (4,'North Portrait','portra-400',.99,.94,.13,.09,.02,0,-.015,.33,.12,0),
 (5,'Wire Service','hp5-mono',1.16,0,.34,.08,0,0,0,.17,.07,.03),
 (5,'Pearl Grey','hp5-mono',.93,0,.15,.13,.05,0,0,.42,.2,-.02),
 (6,'Oxide','vision3-500t-2383',1.19,.73,.32,.32,.04,.52,.085,.38,.18,.04),
 (6,'Blue Hour','eterna-3513',.98,1.08,.18,.28,.09,0,-.11,.49,.11,-.02),
 (7,'Clean Day','z-look-10-daylight-2383',1,1,.04,.04,0,0,0,.18,.06,0),
 (7,'Quiet Night','vision3-500t-2383',1,.99,.09,.06,0,0,0,.24,.1,0)]
def generate():
    presets = sorted((root/'presets').glob('*.json'))
    looks, rows = [], []
    for family,name,key,*values in recipes:
        path = root/'presets'/(key+'.json')
        stock = json.loads(path.read_text())['stock']
        label = families[family]+' / '+name
        looks.append(dict(id='studio.'+name.lower().replace(' ', '-'),name=name,
            category=families[family], mono=family==5, parameters=dict(zip(fields,values,strict=True)),
            dependencies=dict(preset=key,stock=stock,profile='Natural v1')))
        rows.append('    {'+json.dumps(label)+', '+str(presets.index(path)+1)+', '+', '.join(map(str,values))+'},')
    assert len({x['id'] for x in looks}) == len(looks)
    data=dict(schema='chroma.factory/1',engine='1.0.3',compatibility='Studio combined',
        locks=['stock and profile','texture'],intensity='Absolute from neutral, geometric contrast, discrete stock and profile in Fixed',
        validation='Host review pending', looks=looks)
    (root/'factory/looks.json').write_text(json.dumps(data,indent=2)+'\n')
    (root/'ofx/src/factory_rows.inc').write_text('\n'.join(rows)+'\n')
if __name__ == '__main__':
    generate()
