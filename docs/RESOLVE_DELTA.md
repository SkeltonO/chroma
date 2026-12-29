# Split migration candidate · 27 December 2026

The private macOS candidate restores ten 1.0.2 descriptor defaults across Negative and Print. See [split setup and migration](SPLIT_CALIBRATION.md) before loading a project saved with an earlier 1.0.3 candidate. Combined effects keep their current defaults. Precision DCTLs now pass slider values into helpers explicitly and use labels without nested parentheses or commas.

The installation hashes and rollback scripts below refer to the earlier selector build only. Use the packaged installation instructions for this candidate.

## CHROMA 1.0.3 development build · 26 December 2026

The macOS universal OFX starts with SHA-256 0c4021e1ce550959. Resolve 21.1.0.14 mapped it after restart. No public release. The engine, generated stock coefficients, DCTL maths and default colour path are unchanged.

- Studio now applies Print aim trim from factory looks. Older Studio snapshots load a missing trim as zero. Reapplying a recipe can therefore change a previously authored Studio grade. Save the original first.
- Light retains separate grain and halo gauges. Studio, Lab and the split pair also have Texture format. Existing indices 0–3 are unchanged. Super 8, Super 16, VistaVision, 70mm projection and 15-perf 65mm are creative size, amplitude, halo and MTF starting points. They are not measured film profiles. Set by hand retains current values. Disable Use negative texture only to adjust Print texture.
- Set both scene and stock range above zero before adjusting the rescale pivot or saturation awareness. Light wrap can now use the threshold with negative halation off.
- [Split setup](SPLIT_CALIBRATION.md) and [14 matched looks](../powergrades/split/README.md). The film stage link carries floating-point density. Do not send it through a display LUT. Negative Space and Look Development are separate tools. Tetra is in Look Development and FL_Tetra. No new Lab vertex controls were added.
- The companion browser now separates browsing from application. The 166 profiles comprise 65 cinema negatives, 74 fixed finishes and 27 prints. The 1,894 generated combinations include fixed finishes. Three reported characteristic-curve fits and 163 modelled profiles do not establish measured spectral accuracy. No new calibration was promoted.

## Stock selector

Open **Film and Print** on a combined node or **Input** on Negative. Set **Film family** to narrow **Film stock**. Choosing a family only changes the menu. Select a stock to change the image. **All families** returns to the original selector. Studio and Lab also expose **Film format**, **Rendering mode** and **Print / paper**. Light keeps the shorter workflow. Print uses its existing printer controls. The saved stock indices remain authoritative.

**Stock Browser** groups manufacturer, collection, name or code, selection and profile evidence. Use Next negative or Next print to cycle through the matching records. Apply commits the preview. The family field narrows film choices. Manufacturer and search terms narrow browser results. A fixed finish disables independent print selection. The browser locks out applying a preview to the wrong stage. A direct search without a preview can apply the next hit. Clear filters keeps the active grade. Existing texture values are retained on browser application. Use Film format to load new texture values.

Toggle favourite acts on a preview. Recent shows browser applications, newest first. The companion editor and native controls share local markers under ~/.filmlab/presets/.stock-browser. The editor shows curve evidence and source IDs where available. Manufacturer grouping uses names and registry keys. Other labels includes unrecognised makers. The rendering menu specifies processing paths. Fit status is evidence about a curve, not an extra rendering path.

## Local installation

The local bundle is already installed. For a private test Mac, quit Resolve and back up FilmLab.ofx.bundle under /Library/OFX/Plugins. Copy the supplied OFX bundle to that directory, avoiding duplicate installations. Copy the flat DCTL contents to the Resolve LUT folder and refresh the list. Restart and add a fresh node. Use the supplied split presets through the plugin preset buttons. They are not Gallery imports. The build is ad hoc signed and has no distribution notarization. Restore the previous bundle with Resolve closed if needed.

## Verification and stress checks

On the final selector build, Resolve 21.1.0.14 on a duplicate QA timeline showed a filtered Motion picture negative menu, separate Negative and Print configurations and a disabled print menu on Portra 400. On the same HD frame, browsing changed zero of 6,220,800 channel values. Switching 5219 to 5207 changed 5,663,934 values. Switching 2383 to 2393 changed 6,218,030. Both Undo operations and a project reopen restored the original pixels exactly. Native mock tests covered all 139 film menu entries. The focused run passed 61 tests with one skipped for missing Portra curve data. The final selector build passed 46 modules in 209.6 seconds. Favourites and recent selections were confirmed in Resolve. Live keyframe automation, other hosts and sustained full-resolution playback remain open.

Six saved Light, Studio and Lab nodes plus a repeat matched the previous 1920×1080 RGB48 TIFF pixels exactly on frame 175 of one private clip. The 210 external Metal checks and both installed DCTL copies passed. The GPU parity run peaked at 4.624e-6 or less. At HD the standalone combined legacy RGB pass took 19.73 ms and spectral took 16.04 ms on M1 Pro. Different runs and configurations vary. These are kernel harness samples, not timeline throughput.

1. Keep the original master unchanged. On a duplicate verify input CST, group routing and output transform visually. Compare a fresh effect and a saved node. Check search, drag, numeric entry, undo, reset, two instances, keyframes and reopening.
2. Load a matched pair, test DNS and RGB independently and inspect at full size. Toggle print texture, check motion and compare render against playback. Confirm no extra grain, glow or tone mapping. Check all gallery imports in isolated QA.
3. Review varied skin tones, mixed light, deep shadows, clipped highlights, saturated signs, architecture and fine detail on independent material. Previously graded guide plates showed exaggerated skin contrast. Check neutral source levels first. Record frame rate, dropped frames, memory, output levels and reproduce failures with saved presets.
4. Run python3 -m filmlab doctor after restart. A stale inspector may require a fresh node. For local rollback close Resolve and run python3 build/browserqa/install.py restore from the project root. This restores the preceding inspector iteration. The original f73eee07 bundle is also preserved under build/finish/rollback. To reinstall this exact local candidate use python3 build/browserqa/install.py install before rebuilding. Compare hashes before using any older archive with the same version.

Local evidence is in build/finish, build/gallery-delta and build/grades. The later web chat review identified the stock hierarchy and separate scan and print workflows. No competing code or coefficients were imported. Existing scene-range mapping, 81-band integration, density handoff and shared Tetra geometry were retained. No competitor equivalence or calibrated scanner emulation is claimed.


## Three-strip addition

[Studio and Lab presets](../powergrades/three-strip/README.md) use the existing estimated dye-transfer mode. An additional 1920 × 1080 synthetic CPU/Metal colour-path test measured peak absolute error 1.79e-7, with CPU 27.60 ms and Metal 3.21 ms in one run. This excludes host overhead. All 6,220,800 channel values matched between repeated Resolve exports. The Python client exited abnormally after writing the initial comparison TIFF. It decoded successfully, Resolve stayed open and the subsequent two exports succeeded.

## QA4/QA5 verification & two-colour dye transfer

- **Two-colour Technicolor DCTL (`FL_Technicolor_2Strip.dctl`)**: Standalone interpretive two-record separation / inverse-relief subtractive dye-transfer model (`filmlab/dctl_two_strip.py`, `tests/test_two_strip.py`). Rows sum to 1.0 for achromatic preservation (`0.18 → 0.18`), zero dye separation collapses to neutral monochrome density, and no measured historical filter or dye curves are claimed. `251/251` external Metal checks pass; Resolve compiled and exported a genuine DRX/DPX pair (`mad=17.36`, `64.3%` chart pixels changed, byte-exact reapply).
- **Cold-load preset mismatch resolved**: On `CHROMA 102 archive on 103 97d27c9` / `FilmLab preset verification`, the previously reported frame-1 hash (`becc24934af8ae526d26b10b239edb1a660ae41106010c72e34807e096487e09`) matched `01:00:00:00` (frame 0) byte-for-byte on two separate exports, while `01:00:00:12` (frame 12) produced `521dc480b2527a3d5b3fde117cf8fe72fd4e771c7af7128ad60a4a04abcda0d5` cold and warm. The discrepancy was a Resolve timeline seek-flush timing artifact on the test harness, not plugin nondeterminism.
- **QA4 benchmarks & dynamic parameter sweeps**: On `CHROMA 103 synthetic 97d27c9` (`FilmLab serial nodes`, 48-frame ProRes 422), two repeat exports matched frame-for-frame MD5 at both **1920×1080** (`6.53s / 6.38s`, `7.35–7.53 fps`) and **3840×2160** (`22.48s / 22.25s`, `2.14–2.16 fps`). A 39-step C++/Metal dynamic-parameter sweep (`exposure`, `contrast`, `saturation`, `bleach`, `push`, `amount`, and `kModeThreeStrip`) peaked at `2.38e-6` CPU-vs-Metal error with `0.0` grain repeat diff and monotonic exposure response.
- **Silver master recipe note**: `powergrades/production/08-silver.json` names `Tri-X 400 / Kodak 2302`, but `trix400` is a fixed-finish still stock (print menu disabled in split `Negative → Print`). For a split monochrome pair with `kodak_2302`, use `kodak_5222` (Double-X 5222).
