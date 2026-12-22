# Natural v1 SDR evaluation

## Reproduction

Run from the project root with NumPy and Pillow installed. The four authorised guide sources are listed in [plates](plates/README.md). The script reads local files only. Missing photos are skipped. Check for four plate IDs in both metrics files before comparing.

```sh
mkdir -p build/natural/baseline
git archive 4d16cb3 | tar -xf - -C build/natural/baseline
python3 tools/natural_review.py --baseline build/natural/baseline
clang++ -std=c++17 -O2 -Iofx/src tools/natural_parity.cpp -o build/natural/parity
python3 tools/natural_review.py --native build/natural/parity
python3 tools/gen_dns_bridge.py
```

The first run uses the original Python package. The second checks exact Legacy equality against the saved float64 arrays, renders Natural, then writes metrics, contact sheets, a colour-only JSON look, a display-linear DCTL and sRGB cubes under build/natural. The source CSVs used by the separate stock fits are local only. These photographic renders use the shipped modelled stock pair.

## Measured response

500T / 2383, conventional RGB, no texture. Exposure is scene-linear 0.18 times two raised to EV. Render to sRGB, decode to linear Rec.709 and evaluate 1,537 levels from −12 to +12 EV inclusive. Log slope uses centred differences on log2 luminance. Neutral spread is maximum RGB range in linear output. Values below are from the Python reference on 22 December 2026.

| Measurement | Legacy | Natural v1 |
| --- | ---: | ---: |
| Green at middle grey | .180000 | .180000 |
| Log slope there | 1.56540 | 1.56250 |
| Maximum neutral spread | .000321 | .000211 |
| Green at +1 | .506234 | .413387 |
| Green at +2 | 1 | .614891 |
| Green at +3 | 1 | .698243 |
| Green at +4 | 1 | .719084 |
| Green at +5 | 1 | .723378 |
| Green at +6 | 1 | .724221 |
| All channels at least 1 minus 1e−12 | 651 | 0 |

The minimum Natural green increment was 6.08e−10. Such small float64 differences may disappear at delivery precision. The current print asymptote leaves substantial display headroom. Evaluate highlight brightness and perceived contrast before choosing the final shoulder. This result establishes no HDR capability or aesthetic preference.

The current native CPU colour path was compared against the Python reference on the wedge, hue sweeps, gradients, channel patches and four photographs. Peak absolute sRGB error was 4.231e−6. This exercises renderPixel and projection without OFX host conversion. Legacy Python reproduced all eight baseline arrays exactly.

## Local plates

These are already rendered JPEGs interpreted as sRGB. A linearised JPEG cannot restore scene radiance. Fractions below count pixels reaching the upper boundary in **any** channel, including deliberate gamut fitting. These are signals for inspection, not estimates of lost scene detail.

| Plate | Legacy | Natural |
| --- | ---: | ---: |
| Portrait 33003462 | 13.27% | 0.073% |
| Red jacket 1681010 | 5.77% | 0.113% |
| Street 1486222 | 13.12% | 0.939% |
| Night 2506923 | 7.42% | 1.389% |

Review blind.png first, recording A, B or tie per row for skin, dimension, shadow, highlights, colour separation, coherence, grading latitude and naturalness. Then inspect review.png, crops.png, exposure.png and waveform.png. The waveform uses encoded Rec.709 weights. Reveal blind-key.json last. This test isolates colour. It does not compare default texture or competing products.

## Export verification

8,192 deterministic random sRGB triplets, trilinear interpolation against direct rendering. Absolute error in encoded channels.

| Size | RMS | 95th percentile | Maximum |
| --- | ---: | ---: | ---: |
| 33³ | .001105 | .000701 | .037856 |
| 65³ | .000411 | .000167 | .023785 |

The remaining worst-case error merits boundary and shaper testing before monitor deployment. Both exporters exclude spatial controls and test charts. The Python writer now advances red first even outside Resolve. Old exported files are untouched. Natural DCTL expects scene-linear Rec.709 and emits bounded display-linear light. Its supported control subset is smaller than OFX. Arithmetic was tested with a C++ shim, with actual Resolve compilation pending.

## Comparison ingestion

Run `python3 tools/compare_renders.py build/natural/pair_33003462.json`. A manifest contains two objects. Each records product, version, settings, file, source_sha256, frame, input, output, view and texture. Use matching float H×W×3 NPY files and keep the source hash independent from each render hash. The tool rejects mismatched metadata, dimensions and non-finite values. Four local pairs passed and a frame mismatch was rejected. The resulting signal differences are not perceptual scores. Record licence limitations and grain locks in settings. Acquire matched camera-original plates, chart references and competitor outputs before making comparative claims.
