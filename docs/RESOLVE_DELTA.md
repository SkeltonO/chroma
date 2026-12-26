# CHROMA 1.0.3 development build · 26 December 2026

The macOS universal OFX starts with SHA-256 72d73bc37ad10977. Resolve 21.1.0.14 mapped it after restart. No public release. The engine, generated stock coefficients, DCTL maths and default colour path are unchanged.

- Studio now applies Print aim trim from factory looks. Older Studio snapshots load a missing trim as zero. Reapplying a recipe can therefore change a previously authored Studio grade. Save the original first.
- Light retains separate grain and halo gauges. Studio, Lab and the split pair also have Texture format. Existing indices 0–3 are unchanged. Super 8, Super 16, VistaVision, 70mm projection and 15-perf 65mm are creative size, amplitude, halo and MTF starting points. They are not measured film profiles. Set by hand retains current values. Disable Use negative texture only to adjust Print texture.
- Set both scene and stock range above zero before adjusting the rescale pivot or saturation awareness. Light wrap can now use the threshold with negative halation off.
- [Split setup](SPLIT_CALIBRATION.md) and [14 matched looks](../powergrades/split/README.md). The film stage link carries floating-point density. Do not send it through a display LUT. Negative Space and Look Development are separate tools. Tetra is in Look Development and FL_Tetra. No new Lab vertex controls were added.
- The companion browser now separates browsing from application. The 166 profiles comprise 65 cinema negatives, 74 fixed finishes and 27 prints. The 1,894 generated combinations include fixed finishes. Three reported characteristic-curve fits and 163 modelled profiles do not establish measured spectral accuracy. No new calibration was promoted.

## Stock selector

Use a fresh Studio, Lab, Negative or Print instance. Open Film and Print, Input or Print and Printer Lights. The original stock menus still apply immediately. For non-destructive browsing use the following controls.

1. Select manufacturer, family and Catalogue, Favourites or Recent. Search by words, code or alternate gauge number. Manufacturer groups use available names and registry keys. Other labels includes records with no recognised maker. Legacy display labels remain for compatibility.
2. Click Browse negatives or Browse prints to cycle. Preview selection shows the proposed record and curve evidence. This is a text preview. Active pair shows the grade. Toggle favourite acts on the preview. Recent shows successful search applications, newest first. The companion and native browser share local markers under ~/.filmlab/presets/.stock-browser.
3. Click Apply negative or Apply print. For split stages use Set matching negative or Set matching print to align the counterpart. A fixed finish blocks an independent print. Clear filters leaves the grade intact. Applying from search keeps the existing texture trims. Use the format selector to seed new values. With a search and no preview, Apply goes directly to the next match. Light retains the short search and apply workflow.
4. Use the Film Stock Editor for curves and profile inspection. A curve fit does not validate spectral, grain or halation data. Additional EI, processing and format choices are not inferred from a stock name.

## Verification and stress checks

Six saved Light, Studio and Lab nodes plus a repeat matched the previous 1920×1080 RGB48 TIFF pixels exactly on frame 175 of one private clip. The 210 external Metal checks and both installed DCTL copies passed. The GPU parity run peaked at 4.624e-6 or less. At HD the standalone combined legacy RGB pass took 19.73 ms and spectral took 16.04 ms on M1 Pro. Different runs and configurations vary. These are kernel harness samples, not timeline throughput.

1. Keep the original master unchanged. On a duplicate verify input CST, group routing and output transform visually. Compare a fresh effect and a saved node. Check search, drag, numeric entry, undo, reset, two instances, keyframes and reopening.
2. Load a matched pair, test DNS and RGB independently and inspect at full size. Toggle print texture, check motion and compare render against playback. Confirm no extra grain, glow or tone mapping. Check all gallery imports in isolated QA.
3. Review varied skin tones, mixed light, deep shadows, clipped highlights, saturated signs, architecture and fine detail on independent material. Previously graded guide plates showed exaggerated skin contrast. Check neutral source levels first. Record frame rate, dropped frames, memory, output levels and reproduce failures with saved presets.
4. Run python3 -m filmlab doctor after restart. A stale inspector may require a fresh node. For local rollback close Resolve and run python3 build/finish/selector/install.py restore from the project root. This restores the preceding development build. The original f73eee07 bundle is also preserved under build/finish/rollback. To reinstall this exact local candidate use python3 build/finish/selector/install.py install before rebuilding. Compare hashes before using any older archive with the same version.

Local evidence is in build/finish, build/gallery-delta and build/grades. No identifiable Fotufilm research was found in the supplied material or project search. Existing scene-range mapping, 81-band integration, density handoff and shared Tetra geometry were retained. No competitor equivalence or calibrated scanner emulation is claimed.
