# FilmLab reference controls

## Scope and reproducibility

Run `python3 tools/inventory_reference.py` on the test Mac to regenerate
`build/reference-controls.csv`. Each row includes a candidate identifier,
a classification, the string location in the decoded ARM64 listing and a binary
SHA-256. The script reads local files without running the plugins.

| Installed bundle | SHA-256 prefix | Distinct candidates |
|---|---|---:|
| PhotoChemist3Beta (Resolve reports 3.4.0 Lite) | 3329a3163c8e | 416 |
| Genesis | 830abd2c52d8 | 49 |
| Contour | 91665afb09ef | 75 |
| spektrafilm (manifest 0.4.1) | ec587fa8e5d5 | 567 |

The 1,107 names include switches, actions, stored state, experimental features
and possibly unused controls. Dynamically generated names and identifiers outside
the inspected ranges may be missing. The Lite edition may expose fewer tools.
The counts cannot establish UI coverage, numeric defaults, runtime order or
equivalence between engines. The SpektraFilm count covers the main bundle only.

## What each reference contributes

| Reference | Observed families | FilmLab comparison and outstanding work |
|---|---|---|
| [PhotoChemist guide](https://tools.dec18studios.com/color-grading-tools/photochemist/complete-guide/) | A 43-band model from 360 to 780 nm, negative and print processing, sensitivity and dye controls, printer calibration, projection and texture. | Digital Negative Space samples 380–780 nm at 5 nm. Its generic layer curves and preintegrated signed capture are modelling choices. The denser grid does not establish higher accuracy. Test real stock spectra, illuminants, layer response and grey tracking independently. |
| [Genesis](https://cullenkellycolor.com/genesis) | Independent stock choices, exposure, push/pull, two bleach controls, printer lights, interimage effects, grain, halation, display rendering. | Match stage ordering and units. Compare a neutral baseline with one change at a time. Test each stock pair in the combined and split render paths. Printer-point signs, calibration and display transforms can change the result. |
| [Contour](https://cullenkellycolor.com/contour) | Contrast, split toning, saturation, split saturation, density and hue. Local controls include curve previews, paired axes, focus, masks and section resets. | FilmLab Look Development keeps individual colour trims. Check mask transitions, neutral preservation, bypass and preview output. An artistic hue mask does not define an emulsion response. |
| [SpektraFilm process overview](https://docs.darktable.org/usermanual/development/en/module-reference/processing-modules/spektrafilm/) | Local manifest specifies scene-linear RGB with Rec.2020 default primaries. The local bundle contains spectral-upsample resources and controls for negative scan, paper, DIR couplers, preflash, filtration, grain, lens, gate, damage and scanner. | Compare the same scene after converting each input correctly. Separate camera filtration from printing and scanning. The linked darktable module provides background only. The local OFX implementation may differ. |

## PhotoChemist controls by function

| Stage | Representative local identifiers | Comparison |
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
at HD and UHD. Report pixel error for identical FilmLab paths and measured
differences for other vendors. Matching labels or menu positions alone gives
no evidence of identical rendered results.
