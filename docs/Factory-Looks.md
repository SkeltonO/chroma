# CHROMA 1.0.3 · Factory Looks

In DaVinci Resolve, start with a new Studio or Lab instance on a duplicate clip. Set the input and output for the actual signal. Pick **Clean Day** for a light starting point, **North Portrait** for restrained colour or **Retained Silver** for a denser low-chroma image. The menu contains 32 authored looks in eight families.

**Fixed** selects the negative, print or integral paper, and Natural v1. **Creative Only** keeps those choices. Lock stocks and profile to protect them in either mode. Lock texture to preserve grain, halation and diffusion. Print aim trim is Lab-only. Shoulder and shadow controls require Natural v1 and a compatible output. Camera encoding, exposure, white balance and output are left alone.

**Creative intensity** reapplies the recipe from neutral, interpolating contrast geometrically and linear controls in their native units. At zero, Fixed still selects the stock and profile. Use the main amount to blend the whole effect. The selector and intensity are editing actions. Animate the underlying controls for transitions. Modified indicates subsequent edits. Reset reapplies full intensity within the current mode and locks. Manual stops recipe application and leaves current values in place. Use Preset files to save an editable .flpreset before changing looks.

Fresh Studio and Lab nodes use Skin balance 0.72, Shadow detail 0.65 and Highlight roll-off 0.35. For the earlier starting point, set those three controls to zero. Factory colour trims can change the shoulder and shadow values. The 250D reference button applies its own settings.

**Pocket Camera** adds warm grain and a soft shoulder. **Cold Silver** combines bleach bypass and low saturation with a cool print bias. Use Creative intensity to reduce either treatment while keeping exposure independent.

## Historical treatments

Dye Theatre uses the Eterna Vivid and Fuji print models with increased chroma and contrast. It is a creative interpretation (E), without measured three-strip separation or dye-transfer spectra. Retained Silver and Oxide use the existing bleach-bypass control, with different cooling, grain and diffusion. Treat these as artistic recipes (E). No measured stock classifications changed.

## Candidate checks

Before a production session, check a grey ramp, highlights and several complexions at timeline resolution. Toggle CPU and Metal if available. Save, reopen and compare a still. Check Creative Only retains the input stocks, then reset with texture locked. The PowerGrade JSON files are build instructions. Follow Resolve-Stage-Setup.md for native export.
