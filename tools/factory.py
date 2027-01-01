"""Compile the append-only Studio and Lab factory menu. Existing preset menu stays intact."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from filmlab import __version__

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
 (7,'Quiet Night','vision3-500t-2383',1,.99,.09,.06,0,0,0,.24,.1,0),
 # Preserve the first sixteen indices for saved OFX choices.
 (7,'Neutral Cinema','z-look-05-250d-print',1.015,.985,.075,.055,0,0,0,.26,.105,0),
 (7,'White Sweep','z-look-10-daylight-2383',1.055,.975,.02,.015,0,0,0,.36,.14,-.005),
 (1,'Field Notes','z-look-14-eterna-pastel',1.025,.92,.155,.075,0,0,.005,.37,.185,.005),
 (1,'Concrete and Glass','vision3-250d-2393',1.12,.875,.045,.025,0,0,-.025,.31,.085,.02),
 (3,'Side Light','portra-400',1.085,.935,.105,.095,.015,0,.015,.38,.145,.015),
 (3,'Linen','portra-soft',1.025,.895,.065,.065,.01,0,.01,.29,.115,-.005),
 (0,'Noon Exterior','z-look-10-daylight-2383',1.075,1.02,.055,.09,.005,0,.02,.45,.13,.015),
 (0,'Amber Interior','z-look-11-tungsten-premier',1.08,.925,.14,.14,.025,0,.055,.4,.16,.02),
 (0,'Last Train','z-look-13-night-3510',1.045,.95,.195,.19,.01,0,-.035,.465,.205,.01),
 (0,'Pastel Print','z-look-14-eterna-pastel',.965,.91,.11,.115,.035,0,.02,.39,.185,-.015),
 (2,'Slide Projector','z-look-12-eterna-chrome',1.165,1.065,.075,.045,0,0,-.01,.2,.035,.03),
 (2,'Archive Print','vision3-250d-2393',1.105,.835,.225,.125,.035,.115,.05,.335,.135,.025),
 (1,'Dense Red','z-look-11-tungsten-premier',1.145,.975,.165,.11,.005,.095,.035,.325,.075,.045),
 (5,'Silver Screen','z-look-15-silver-2302',1.085,0,.195,.105,.015,0,0,.36,.13,.015),
 (4,'Pocket Camera','z-look-03-small-format',.885,1.14,.39,.315,.07,0,.075,.55,.24,-.045),
 (6,'Cold Silver','bleach-bypass-80',1.22,.47,.12,.035,0,.58,-.085,.21,.065,.065),
 (2,'Technicolor Process III','vision3-250d-2393',1.035,.93,.175,.125,.025,0,.025,.35,.115,.015),
 (2,'Technicolor Process IV','vision3-250d-2393',1.07,1.055,.11,.085,.01,0,.005,.33,.095,.02)]
# Native engine codes. OFX menu choices use a different numbering scheme.
process_modes = {'Technicolor Process III':8, 'Technicolor Process IV':9}
# Operating notes are keyed by name so an insertion cannot shift their meaning.
intent = {
 'Technicolor Process III':'Modelled two-colour dye transfer. Compare red fabric and cyan shadows, then check blue skies for lost separation.',
 'Technicolor Process IV':'Modelled three-colour dye transfer. Balance neutral whites before comparing skin, green foliage and vivid reds.',
 'Pocket Camera':'Warm, soft small-format colour with visible grain. Check bright practicals before raising halation.',
 'Cold Silver':'Cool, nearly monochrome silver retention. Preserve one saturated accent and inspect shadow separation.',
 'Arc Light':'Tungsten stage light. Set faces first and check the warm rims on practical lights.',
 'Summer Reel':'Warm daylight print. Balance on a grey card and watch sunlit red fabric.',
 'Glass Station':'Cool urban exteriors. Retain neutral concrete and inspect shadow detail.',
 'Open Window':'Window light. Place skin before adjusting the soft shoulder on curtains.',
 'Dye Theatre':'Creative dye-transfer palette. Check vivid costumes against skin and reduce intensity if needed.',
 'Retained Silver':'Restrained colour with strong silver retention. Check coat texture in deep shadows.',
 'Silk Paper':'Soft portraiture. Start on the lit cheek and check diffusion around eyes.',
 'Flash Red':'Graphic flash editorial. Watch the red channel on fabric and lips.',
 'Sunday Album':'Warm, grainy nostalgia. Match daylight balance before judging orange tones.',
 'North Portrait':'Cool daylight portrait. Compare open shade with the lit cheek.',
 'Wire Service':'Hard monochrome reportage. Hold the darkest textured clothing above black.',
 'Pearl Grey':'Soft monochrome. Preserve tonal spacing across skin and pale backgrounds.',
 'Oxide':'Distressed silver and warm grain. Use sparely on faces and check specular edges.',
 'Blue Hour':'Atmospheric dusk. Set neutral balance upstream and check blue signs for clipping.',
 'Clean Day':'Clean daylight base. Compare white and grey patches before adding contrast.',
 'Quiet Night':'Gentle low-light base. Inspect dark fabric before increasing grain.',
 'Neutral Cinema':'Balanced 250D print. Set grey first, then compare skin under mixed light.',
 'White Sweep':'Clean commercial product shots. Set diffuse whites below specular peaks.',
 'Field Notes':'Documentary daylight. Retain detail across shade and sun between cuts.',
 'Concrete and Glass':'Architectural separation. Check window reflections and fine lines without diffusion.',
 'Side Light':'Dimensional portraiture. Place the key cheek and retain detail on the fill side.',
 'Linen':'Restrained editorial naturalism. Compare fabric colour against neutral skin.',
 'Noon Exterior':'Fine-grained 50D. Check bright masonry under direct sun before lifting shade.',
 'Amber Interior':'Low-key 200T. Balance on faces and let warm practicals roll off.',
 'Last Train':'Night exterior on 500T. Protect neon signs and inspect shadow noise at full size.',
 'Pastel Print':'Soft Eterna daylight print. Hold separation between pale sky and skin.',
 'Slide Projector':'Creative reversal-style contrast on a negative and print pair. Protect bright saturated colours.',
 'Archive Print':'Historical cinema interpretation. Set wardrobe texture before judging the warm silver tint.',
 'Dense Red':'Dense tungsten print. Watch dark reds and reduce intensity on close skin.',
 'Silver Screen':'Monochrome motion print. Check smooth highlight transitions on backlit faces.',
}

def generate():
    presets = sorted((root/'presets').glob('*.json'))
    looks, rows = [], []
    for family,name,key,*values in recipes:
        path = root/'presets'/(key+'.json')
        stock = json.loads(path.read_text())['stock']
        label = families[family]+' / '+name
        looks.append(dict(id='studio.'+name.lower().replace(' ', '-'),name=name,
            category=families[family], workflow=intent[name], mono=family==5, parameters=dict(zip(fields,values,strict=True)),
            dependencies=dict(preset=key,stock=stock,profile='Natural v1')))
        if name in process_modes:
            mode = process_modes[name]
            looks[-1]['dependencies']['processingMode'] = mode
            values.append(mode)
        rows.append('    {'+json.dumps(label)+', '+str(presets.index(path)+1)+', '+', '.join(map(str,values))+'},')
    assert len({x['id'] for x in looks}) == len(looks)
    data=dict(schema='chroma.factory/1',engine=__version__,compatibility='Studio and Lab combined',
        startingPoint='Fresh combined node, correct input and output encoding, upstream balance, exposure 0 stops. Fixed mode at full intensity with locks off. Exposure is preserved.',
        locks=['stock and profile','print','colour trims','texture'],intensity='Absolute from neutral, geometric contrast, discrete stock and profile in Fixed',
        validation='Host review pending', looks=looks)
    (root/'factory/looks.json').write_text(json.dumps(data,indent=2)+'\n')
    (root/'ofx/src/factory_rows.inc').write_text('\n'.join(rows)+'\n')
if __name__ == '__main__':
    generate()
