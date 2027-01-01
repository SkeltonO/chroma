# Moving a grade to Natural v1

**Existing grades stay on Legacy unless explicitly switched.** Natural v1 is an opt-in rendering contract for Light, Studio, Lab, Negative and Print. New combined Light, Studio and Lab nodes default to Natural. New split Negative and Print nodes default to legacy processing. It is independent of Digital Negative Space. This describes the code path under validation. Existing project reopening and export still require the [Resolve checks](RESOLVE_VALIDATION_GUIDE.md).

## Existing preset choices

The original menu values remain serializable. On a new node, use [Factory Looks & Presets](Factory-Looks.md) to apply the corresponding workflow. Keep any personal presets installed in their original order. Do not reapply a preset when simply reopening a graded project. Reapplying a full workflow can overwrite shot settings.

## Preserve a rollback path

1. Keep the original project, preset files, LUTs, DCTLs and plug-in bundle. Record their versions and hashes. Work in a duplicate project with an authorised development build. Never let two builds with identical OFX identifiers compete for loading.
2. Load a legacy project with Natural v1 off. Check saved stock indices, parameter animation, effects, output selection and renders against the original. Stop on any unexpected change. The corrected split mask preview intentionally follows saturation and hue edits. Check [the reproduction](LOOK_DEVELOPMENT_VALIDATION.md) if a grade used Highlight Mode in its output.
3. In a new grade version, enable **Natural v1** in **Digital Negative Space and Texture**. For split nodes enable both switches, one on Negative and one on Print. Preserve the prior DNS choice. Leave the signed connection unchanged. Do not add a bridge unless deliberately grading in [DNS coordinates](DNS_GRADING_BRIDGE.md).
4. Choose the explicit output for your viewing chain. Natural uses a fixed shoulder for display-bound output. Highlight Softness belongs to Legacy. Explicit Linear Rec.709, ACEScct / AP1, DaVinci Intermediate / Wide Gamut and ACES2065-1 / AP0 bypass the Natural shoulder. The output menu item named Legacy is a routing choice distinct from the Natural switch. Keep one downstream viewing path.
5. Save the candidate to a new filename. Verify reopening, presets, caches and export before considering replacement. To roll back, restore the original grade version, matching outputs, presets and assets. Disabling Natural alone cannot undo later control changes.

## File and host compatibility

| Artifact | Handling |
| --- | --- |
| Resolve project | The [native reader](../ofx/src/filmlab_ofx.cpp) defaults absent naturalV1 to zero. Original effect and parameter identifiers remain in use. A new project containing Natural may silently lose that setting in older plug-ins. Keep the old project copy. |
| Native preset | [Preset transfer](../ofx/src/filmlab_preset_io.h) writes CHROMAPreset1 when Natural is off and omits the new switch. Loading v1 resets Natural to off. Enabled looks use CHROMAPreset2 and require a compatible film effect and reader. Do not edit the header to force loading. |
| Portable JSON | [Look validation](../filmlab/look.py) accepts the optional top-level field `"rendering": "natural-v1"`. Missing or `"legacy"` selects Legacy. Older tools may ignore an unfamiliar field. Confirm the renderer and check an exported frame. Native presets and JSON are distinct formats. |
| LUT | [Python export](../filmlab/export_lut.py) now traverses red first and disables spatial effects and test patterns for both export modes. Regenerating older exports can change results. Keep originals, use fresh filenames and compare RGB corners and interior interpolation. Python export clamps output to 0…1. A cube cannot transport the signed DNS link or recreate temporal grain. |
| Stock DCTL | Existing generated stock DCTLs retain their old behaviour. The optional bridge is a separate pair with no stock rendering. Do not substitute it for Negative or Print. |
| Companion and archived hosts | Check the specific input, stock, output and supported settings. A local preview or shared core alone cannot establish DNS, Natural or Resolve parity. The Premiere source in `premiere-archive/` is archived historical reference and is not built, tested or distributed; other non-Resolve hosts are unsupported. |

No migration here requires catalogue expansion, a new effect identifier, production installation or publishing.
