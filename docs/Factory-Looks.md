# CHROMA 1.1.1 · Factory Looks

In DaVinci Resolve, start with a new Studio or Lab instance on a duplicate clip. Set the input and output for the actual signal. Pick **Clean Day** for a light starting point, **North Portrait** for restrained colour or **Retained Silver** for a denser low-chroma image. The menu contains 34 authored looks in eight families.

**Fixed** selects the negative, print or integral paper, and Natural v1. **Creative Only** keeps those choices. Before the first selection, enable **Lock stocks and profile** and **Lock print** to keep your stock pair. The mode and intensity controls become available when a creative look is selected. Switching to Creative Only keeps the current pair and does not undo a previous Fixed selection. Lock texture to preserve grain, halation and diffusion. Print aim trim is Lab-only. Shoulder and shadow controls require Natural v1 and a compatible output. Camera encoding, exposure, white balance and output are left alone.

**Creative intensity** reapplies the recipe from neutral, interpolating contrast geometrically and linear controls in their native units. At zero, Fixed still selects the stock and profile. Use the main amount to blend the whole effect. The selector and intensity are editing actions. Animate the underlying controls for transitions. **Modified** tracks edits to unlocked recipe controls. Changing shot exposure alone leaves it off. Reset reapplies full intensity within the current mode and locks. Manual stops recipe application and leaves current values in place. Use Preset files to save an editable .flpreset before changing looks.

Fresh Studio and Lab nodes use Skin balance 0.72, Shadow detail 0.65 and Highlight roll-off 0.35. For the earlier starting point, set those three controls to zero. Factory colour trims can change the shoulder and shadow values. The 250D reference button applies its own settings.

**Pocket Camera** adds warm grain and a soft shoulder. **Cold Silver** combines bleach bypass and low saturation with a cool print bias. Use Creative intensity to reduce either treatment while keeping exposure independent.

## Applying earlier presets

Open **Factory Looks & Presets** on a fresh instance. Choose a Workflow or Effect entry in **Factory look**. The effect applies the original configuration immediately. In Lens, Look Development and Diffusion, **Reset** restores that effect’s preset defaults. Light, Studio, Lab, Negative and Print offer the 29 original workflows and any personal entries discovered when the host scanned the effect. Negative Space retains **Preset files**.

For example, on a duplicate Light clip, choose **Workflow / bleach-bypass-80**. Check the input encoding, stock and print before comparing the grade. This is a full workflow. To protect shot setup while applying a creative look in Studio or Lab, choose a creative entry in the same menu with **Creative Only**. Set locks before applying. Full workflows can change exposure, input and amount even when creative locks are on. The original 32 creative recipes retain their values and menu positions.

The old choice IDs and order remain in the project. The visible menu routes selections to those settings. Manual keeps the current grade. Personal entries depend on your local preset folder. Back it up before changing computers. Avoid replacing existing graded nodes just to refresh an inspector. Test a fresh node on a copy first.

## Historical treatments

**Technicolor Process III** and **Technicolor Process IV** follow the 29 original workflows. Use Fixed with stocks unlocked to select the corresponding six-band model. Process III uses two colour records and Process IV uses three. Both are unverified interpretations. Creative Only keeps your existing rendering mode. Photo exports translate the creative adjustments only. The Film Elements Vintage Technicolor recipe remains a separate texture treatment.

Dye Theatre uses the Eterna Vivid and Fuji print models with increased chroma and contrast. It is a creative interpretation (E), without measured three-strip separation or dye-transfer spectra. Retained Silver and Oxide use the existing bleach-bypass control, with different cooling, grain and diffusion. Treat these as artistic recipes (E). No measured stock classifications changed.

## Preset, PowerGrade and Film Elements association

The 34 recipes in [looks.json](../factory/looks.json) map to the 29 workflow
snapshots in `presets/` and keep the Natural v1 profile. `python3 -m
tools.factory_consistency` verifies names, families, parameter ranges, duplicate
absence and agreement with `ofx/src/factory_rows.inc` and the preset stock
metadata without rewriting any approved look. The `Film Elements / …` starting
recipes are appended to the Workflow preset menu by the OFX descriptor, which
NVIDIA owns; their source names and defaults are mirrored in the workflow manifest
described in [PowerGrade workflows](../powergrades/docs/workflows.md). Offline
checks do not establish host menu behaviour.

## Candidate checks

Before a production session, check a grey ramp, highlights and several complexions at timeline resolution. Toggle CPU and Metal if available. Save, reopen and compare a still. Check Creative Only retains the input stocks, then reset with texture locked. Check the Workflow preset menu lists the workflow, creative and Film Elements entries on a fresh node. The PowerGrade JSON files are build instructions. Follow Resolve-Stage-Setup.md for native export.
