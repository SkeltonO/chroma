# RC 2 verification

Run ./build.sh, tools/build_cross.sh and ofx/test_metal.sh from the repository root. Assemble with python3 -m tools.package_release and bash packaging/build-gui.sh in a clean public source snapshot with the built ofx and cross directories under build/. Local staging used build/rc2-stage and distribution files are in build/ship130rc2. Only the Metal test harness changed after staging.

The macOS bundle passed codesign verification and contains arm64 and x86_64 slices. The extracted installer binary matched the ZIP. Windows and Linux setup binaries matched their respective stock ZIPs. All seven package digests passed. RC2-manifest.json also covers the guide and both checksum lists. No system installation performed.

Apple M1 Pro results are in RC2-metal.txt. Timing samples were taken during other tests and are unsuitable for performance claims. The signed test exercises mixed signs, a 12 to 8 stop input adjustment, and 0.5 saturation awareness. The mock OFX suite checks v1 and v2 preset compatibility and v3 round trips.

## Calibration limits

The analytic catalogue has 165 entries. Three have reported green layer fit errors in the active provenance registry. The Gold 200 fit mentioned in reference/SOURCES.md has no corresponding fitted designation in the registry. Keep all entries approximate pending reconciliation. No new stock or coefficient was shipped.

For curve-screen.json, call tools.audit_stocks.analyse on each local red, green and blue sensitometric CSV in reference/datasheets/curves/{kodak-5219,kodak-2383-v3,kodak-2393}. SOURCE.md in each directory documents extraction. The 5219 plot uses Status M, ECN-2 and tungsten at 1/50 s. The 2383 and 2393 plots use Status A and filtered tungsten at 1/500 s, ECP-2D and ECP-2B respectively. The test fits alternating samples and evaluates held-out points from the same plot. These residuals measure curve shape only. They cannot establish exposure alignment, spectral fidelity or accuracy of the shipping coefficients. Independent physical validation remains open.
