# CHROMA feature matrix

For Resolve, Light, Studio, Lab, Negative and Print expose full workflow choices.
Lens, Look Development and Diffusion expose effect-specific choices. Negative Space
has no legacy menu. All nine retain file save and load. See [Factory Looks](Factory-Looks.md)
for the separate creative controls.

The [README](../README.md) documents CHROMA's own feature set. No external product
is used as a feature reference. The 1,107 inventory candidates include actions and
stored state. They cannot establish exposed controls, parity or historical origin
of any other product.

Paths below use N for [ofx/src](../ofx/src/), P for [filmlab](../filmlab/) and T for [tools](../tools/).

| Feature | CHROMA implementation and domain | Evidence and next check | Priority / confidence |
| --- | --- | --- | --- |
| Scene exposure → negative density → print light | Light, Studio and Lab share N/filmlab_ofx.cpp render and N/filmlab_core.h renderPixel. | tests/test_ofx_parity.py compares internal scenarios. Match stock, texture and downstream viewing first. | P0 H |
| Input conditioning and filtration | P/pipeline.py decode_transfer, camera_filter and condition_exposure. Named matrices into linear Rec.709 and pivoted stop scaling. | Run primary, near-black and neutral vectors through each host and input pair. | P0 H |
| Negative exposure, development and bleach | N/filmlab_core.h renderPixel and P/curve.py curve. Stop exposure drives soft toe and shoulder. Bleach changes developed density. | N/test_core.cpp exercises split processing. Exposure, push and layer speed interact. | P0 H |
| Development and interlayer controls | P/pipeline.py interimage, crosstalk_matrix, couple_density, spectral_sharpening and neutralise. Matrix and density corrections. | Separate channel overlap from artistic gains. Sweep matrix singular values, tied channels and grey. | P1 M |
| Printer lights and print controls | P/pipeline.py printer_stops and N/filmlab_core.h printDevelopedDensity. CHROMA uses 25 neutral, 12 points per stop, higher points darken print. | Validate one-point derivatives and lamp ceilings apart from projector power. | P0 H |
| Spectral exposure and printing | T/gen_negative_space.py lobes and dyes → N/dns_tables.h → N/filmlab_core.h transmitBands. Preintegrated capture, 81-band transmission and observation. | [Spectral assessment](SPECTRAL_CALIBRATION_REPORT.md). Generic layers, projection versus paper or scan. | P0 H |
| Stock authoring and sensitivity curves | P/panel.py PanelModel.draft_preview and curve_points, P/curve.py apply_response and adjust_density, N/filmlab_ofx.cpp readMasterCurves. | tests/test_panel_live.py covers handoff. Nine-band response changes project into RGB. | P1 H |
| Grading coordinates | N/filmlab_core.h renderPixel emits signed DNS offsets. T/gen_dns_bridge.py generate adds an optional affine pair around 0.5. | [Bridge tests](DNS_GRADING_BRIDGE.md) cover float arithmetic and split print. | P1 M |
| SDR luminance shoulder and chroma fit | P/pipeline.py natural_display and N/filmlab_core.h naturalDisplay. SDR luminance shoulder and chroma fit. Explicit extended outputs bypass the fit. | Film output already includes print contrast. Compare with one downstream viewing transform. | P0 M |
| Contrast, split and tonal saturation | N/filmlab_lookdev.h lookToneGain and applyLookDev. Linear luma, log-stop masks, RGB gain and optional channel curves. | [Look tests](LOOK_DEVELOPMENT_VALIDATION.md). Tone changes move masks. Sweep neutral pivots and check bypass, preview and reset in Resolve. | P1 H |
| Selective colour, print and masks | N/filmlab_lookdev.h prepareLookDev and lookDevHueDensity. Opponent trims, six smooth sectors, perceptual-looking brightness gain. Print is separate. | Test near-neutral rotation and sector leakage at matched lightness. | P1 M |
| Film texture and grain | N/filmlab_core.h grainSample, renderPixel and printDevelopedDensity. Shared and individual seeded lattice components, density envelope. | [Texture tests](OPTICS_AND_TEXTURE_VALIDATION.md) probe lattice moments. Verify output covariance, seed progression and gauge scaling. | P2 M |
| Halation, light wrap and MTF | P/pipeline.py halation and apply_mtf, N/filmlab_core.h finishFrame. Negative light versus print transmission, adjacency and blur. | tests/test_ofx_parity.py checks edge isolation. Texture sync suppresses independent print texture. | P2 H |
| Modular optics | N/filmlab_lens.h render, applyOpticalContrast and applyHighlightFringe. Linear sampling, radial distortion, aberration, vignette, coma and aperture effects. | N/test_lens.cpp probes bands and aperture. Procedural settings require field-position PSFs before any measured profile claim. | P2 H |
| Diffusion profiles | N/filmlab_diffusion.h applyDiffusion. Alpha-weighted multiscale scatter, threshold, veil and tint. | N/test_diffusion.cpp and N/test_image_controls.cpp. Combined film diffusion differs. Test edges, transparent pixels and stacked nodes. | P2 H |
| Premiere compatibility (archived, unsupported) | [FilmLab.cpp](../premiere-archive/src/FilmLab.cpp) Render calls renderPixel and finishFrame with host packing. | Archived historical source; not built, tested or distributed. | Archived · H |

Treat externally licensed code, data and rendered comparisons as distinct assets.
This mapping imports none of them. Record licence, attribution, redistribution
terms and approval before adding data or implementation dependencies.
