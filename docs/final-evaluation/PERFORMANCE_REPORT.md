# Performance evidence

M1 Pro, 16 GB. Build with clang++ -O2, Natural v1 and the same generated shader. Run `sh docs/final-evaluation/run.sh --stress` from the private repository. The runner reads the earlier public allocator from 6a50976. It compares that implementation to the existing private buffer reuse path in ofx/src/metal_pixel.mm. Both runs share the current stock, calibration and synthetic RGB workload. See [raw data](benchmarks.json). The first frame is excluded. CPU medians use two timed frames and are indicative only. Metal uses 20. Peak RSS is cumulative across resolutions in each process.

| Resolution | Old Metal ms | Current ms | Time change | Current p95 ms | CPU ms | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
|1920x1080|13.171|6.927|-47.4%|8.785|200.934|108.7|
|3840x2160|39.953|26.7|-33.2%|28.316|730.799|488.5|
|4096x2160|40.416|37.742|-6.6%|41.574|783.474|971.0|
|6144x3456|104.617|96.968|-7.3%|98.749|1795.354|1983.6|
|7680x4320|155.97|161.149|+3.3%|209.864|2826.059|2636.7|
|8192x4320|173.207|161.804|-6.6%|203.808|2989.955|2957.7|

The pool retains one idle shared allocation up to 99,532,800 bytes. It removes repeat allocation within the cap. Two copies and synchronous completion remain. Larger buffers bypass recycling, so differences above UHD should be treated as run variation. In particular UHD 8K was slower. These are sequential single-run measurements, not causal estimates of all GPU work. The maximum observed CPU/Metal absolute difference was below 0.000001. No additional optimisation was installed after the validated build.

## Resolve exports

Resolve Studio 21.1, 48 frames of 24 fps HD H.264 to ProRes 422, serial nodes. The earlier baseline took 6.314 s HD and 22.171 s UHD. The 1.1.0 exports took 6.463 s and 23.172 s (7.43 and 2.07 export frames/s). Concurrent tests limit comparison. These are not playback rates.

## Frame budgets

24, 25, 30, 50, 60, 100, 120 and 240 fps allow 41.67, 40, 33.33, 20, 16.67, 10, 8.33 and 4.17 ms respectively. UHD colour-only p95 fits 30 fps but leaves little time for host overhead. No host frame-rate tier is certified. 12K, dropped presentation frames, live scrubbing, interactive parameter latency, occupancy, thermal throttling and individual optical stage costs were not measured. No precision or quality reductions were used.
