# CHROMA reference controls

## Scope and reproducibility

Run `python3 tools/inventory_reference.py` on the test Mac to regenerate
`build/reference-controls.csv`. Each row includes a candidate identifier,
a classification, the string location in the decoded ARM64 listing and a binary
SHA-256. The script reads local files without running the plugins.

The counts below include switches, actions, stored state, experimental features
and possibly unused controls. Dynamically generated names and identifiers outside
the inspected ranges may be missing. The counts cannot establish UI coverage,
numeric defaults, runtime order or equivalence between engines.

| Installed bundle | SHA-256 prefix | Distinct candidates |
|---|---|---:|
| CHROMA OFX bundle | 96f489a54e9604fbca34a7c05ceb91bf38dfdc5addd886a984399b3d5fd9e45d | 1,107 |

## What each control family covers

| Control family | What it governs | Where it appears |
|---|---|---|
| Input conditioning | Scene range, rescale pivot, camera filter, transfer function | Light, Studio, Lab, Negative, Print |
| Negative development | Exposure, push/pull, developer fog, layer speed/gamma/dmax, bleach, retained silver | Light, Studio, Lab, Negative |
| Print controls | Print contrast, printer lights R/G/B, print aim trim, silver tone | Light, Studio, Lab, Print |
| Textures | MTF pressure, halation, grain, light wrap, anti-halation, bleed weights | Light, Studio, Lab |
| Diffusion | Optical mist amount and radius | Studio, Lab, Diffusion |
| Stock Lab | Toe, shoulder and base density per stage | Studio, Lab |
| Digital Look | Digital contrast and pivot | Studio, Lab |
| Input / Output | Input transfer, processing mode, camera filter, test pattern | All nine effects |
| Printer calibration | Calibration R/G/B, lamp ceiling, ceiling softness | Light, Studio |
| Film Elements | Vignette, lens distortion, gate weave, flicker, dirt, reframe | Studio, Lab |
| Photographic Response | Natural v1 shoulder, chroma fit, signed processing | Light, Studio, Lab, Negative, Print |

## How to qualify a match

Use identical source frames, scene exposure and output colour management. Disable
texture, animated seeds, overlays and optional output transforms first. Compare
grey ramps, saturated patches and negative channel values. Restore one operation
at a time. For spatial effects use a slanted edge, bright impulse and flat fields
at HD and UHD. Report pixel error for identical CHROMA paths and measured
differences across render passes. Matching labels or menu positions alone gives
no evidence of identical rendered results.

## Control identifiers

Representative local identifiers by function:

| Stage | Representative identifiers | Comparison notes |
|---|---|---|
| Input and viewing | `input_primaries`, `rescaler_pivot`, `observer_mode`, `display_peak` | Verify transfer function, scene grey, observer and target luminance before comparing looks. |
| Spectrum and filters | `proc_spec_width_nm`, `proc_spec_meta_mix`, `lens_filter_compensate`, `ir_source` | Generic RGB reconstruction cannot measure infrared or distinguish arbitrary metamers. |
| Emulsion | `neg_red_peak_nm`, `print_blue_sigma_right`, `neg_hd_curve_preset` | Spectral sensitivity controls exposure. A characteristic curve maps log exposure to density. A dye spectrum maps density to wavelength-dependent transmission. |
| Development | `neg_push_pull`, `print_push_pull`, `neg_developer_competition`, `print_dye_inhibition`, `neg_adjacency_radius` | Compare grey, slope and saturation separately. A spatial adjacency effect needs an edge, unlike a channel interaction. |
| Printing and viewing | `printer_lights_red`, `printer_calib_red`, `scanner_lamp_ceiling`, `projector_bulb_preset` | Measure printer exposure before print development separately from projector colour after development. |
| Texture | `neg_grain_layer_correlation`, `print_grain_shape`, `neg_halation_red_spread`, `mtf_neg_iso_coupling` | Check noise variance, channel covariance, radial falloff and resolution response. Channel mix and spread alone do not reproduce the full models. |
| Motion | `film_breath_frequency`, `gate_weave_rotation`, `chemical_bleach` | Check temporal behaviour over a sequence. A still frame cannot validate motion. |
| Calibration and tooling | `auto_calibrate_target_ire`, `mtf_test_pattern`, `lut_prep_disable_grain`, `open_film_stock_editor` | Compare scopes and chart renders. A static 3D LUT omits spatial and temporal processing. |

## How to qualify a match

Use identical source frames, scene exposure and output colour management. Disable
texture, animated seeds, overlays and optional output transforms first. Compare
grey ramps, saturated patches and negative channel values. Restore one operation
at a time. For spatial effects use a slanted edge, bright impulse and flat fields
at HD and UHD. Report pixel error for identical CHROMA paths and measured
differences for other vendors. Matching labels or menu positions alone gives
no evidence of identical rendered results.
