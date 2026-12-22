# RC 2 local validation

The system bundle on Apple M1 Pro passed signature verification. Its binary digest matched the macOS installer and ZIP. The independent OFX loader enumerated all eight entries. All 159 release DCTLs matched byte for byte. Ten extra files remain untouched. The six Natural extras matched and all 33 local JSON presets passed validation, including retained older presets.

Resolve 21.1.0.14 saved and restarted. The process mapped the verified system binary. The same project, timeline and page were restored. Read-only inspection found a DaVinci YRGB project and no FilmLab effect on the current clip. No grading changes or exports were made. This proves discovery and loading only. Managed, ACES, node lifecycle, cache and render checks remain open.

Premiere Pro 25.6.5, Lightroom Classic 15.3 and Capture One 16.8.5.30 were detected. Final Cut Pro was absent from the standard Applications location. No Adobe, Apple or Capture One adapter was certified. See docs/PHOTO_EXCHANGE.md for the standalone interchange preview.

## Performance

Run sh tools/bench_natural.sh . -DNATURAL_V1 on the test Mac after building. RC2-benchmark.txt records 20 timed frames after warm-up and a separate process launch measurement. The synthetic colour path omits host transfers, decode, spatial stages and display I/O. Peak RSS is cumulative. Resolve restarted during the run. These are exploratory timings. Even this reduced 4K Metal workload exceeded the 33.3 ms budget for 30 fps. Profile before making playback claims.

## Open gates

Review materials are local only. The previous blind sheet compares Legacy and Natural v1 using four SDR sources. It does not validate RC 2 signed camera decode, HDR, or host behaviour. Withhold the key until independent scores are recorded. Confirm usage rights before any external distribution. No reviewer was contacted.

## Additional checks

The macOS load check in tools/check_resolve_install.py compared the installed binary against the RC 2 ZIP and verified the matching file inode in the running Resolve process. Resolve rotates its logs, so a missing event in the current log alone cannot establish whether the effect loaded. The current-clip observation above refers to initial project restoration only.

The full gate passed with the photo environment enabled. Two 1024 × 128 TIFF ramps agreed with direct rendering within half a 16-bit code value. The depth, controls, diffusion and lens test programs each exited successfully with clang++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -Iofx/include -Iofx/src. Host failures and GPU cancellation remain untested.

The macOS audit command is python3 tools/audit_candidate.py build/ship130rc2 release/evidence/RC2-manifest.json build/rc2-stage. Compare against a trusted manifest and public source snapshot. All ten assets matched, including licence and vendored XML payload checks for six platform packages. A deliberately altered licence failed. This checks file identity only.
