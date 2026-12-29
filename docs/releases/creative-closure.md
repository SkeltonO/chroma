# Film Elements creative review · 29 December 2026

**Release held. Five owner passes, two not verified, zero failures.** The accepted criteria are natural vignette, integrated optics, optical-only grain preservation, master bypass and unchanged Natural and Light Photographic Response. Owner review remains open for tonal distribution and Studio/Lab recipes. See the [Resolve review instructions](../RESOLVE_VALIDATION_GUIDE.md#film-elements-review).

## Candidate and correction

Base `0000c05c235c108973c4be77577405aaee06b129`. The Optical Only factory action had cleared the negative grain switch and amount and forced UHD scaling. The new mapping retains the negative grain controls and effective scaling for both grain stages. It leaves Film Elements grain off. Rendering equations and calibration are unchanged. This corrects a selector side effect separate from the accepted optical rendering.

The pre-fix preservation assertion failed. The universal OFX build and standalone control tests passed after correction. The mock OFX host in test_presets.h steps through all ten recipes in each descriptor, checks effect amounts and toggles, protected controls, reapplication after edits, master disable and editable control restoration from .flpreset. Run ofx/build.sh from the repository root. Native host reset and live node persistence still need verification.

Installed executable SHA-256 across four paths, strict signature verification and both architectures checked, nine descriptors loaded

`4fc98a7fa5442e930b42ed5ea99c0763ee08fcec34c055f066805c53732a33c7`

Previous executable retained in build/creative-closure/backups, SHA-256

`a728eaec8a4ab178d34eeab1dcd722b4b2b6858129cf39b51493eeedfda39f95`

Quit Resolve after saving work. To restore the previous four bundles run `python3 build/creative-closure/install.py rollback` from the original project root. The script checks hashes and swaps paired bundles. Recovery copies were verified. A live downgrade was not performed.

## Evidence and limits

[Measurements](creative-grain-results.txt) use linear RGB residuals for CPU grain at amount 0.4, density 1, correlation 0.65, seed 3 and size 1.6 scaled from UHD. Each width uses three 32-row patches and a 32-row ramp. Expected standard deviation is 0.024 × 4t(1−t). The nine patch estimates were within 0.5% of prediction. Coverage counts channel samples with absolute residual above 0.005. Horizontal lag-one correlation follows the 1, 2 and 4 pixel cells. Frames 0 and 24 were bit-identical for this fixed seed. This checks static repeatability. It does not assess moving footage.

Camera rows give channel centre, sample count, measured sigma, coverage and predicted RMS for samples within 0.05 of each centre on one decoded DWG frame. Preset rows give output RGB RMS against the reference and maximum absolute difference from the corresponding Studio result. All 20 controlled Metal previews were finite and different from reference. Matched recipe pairs agreed exactly under the same stock and response settings. These previews use captured control settings and a common render harness. They do not represent live descriptor renders. Prior fidelity evidence reported grain CPU/Metal maximum error 1.2516975e-6 and DCTL variance ratio and correlation metric both 1.0. These comparisons were reused for unchanged math.

Resolve Studio 21.1.0.14 on Apple Silicon loaded the candidate. The isolated review timeline reopened with 24 markers and matching source paths. Keep local build/creative-closure media beside Review.drp. Host-rendered switching, bypass, reset, project persistence, movement and subjective assessment remain open. No Intel, Windows or Linux host acceptance is implied.
