# Apple Silicon development measurements

Apple M1 Pro, 16 GiB. 22 December 2026. Build both snapshots first to generate the Metal source. From the project root run the following commands.

```sh
sh tools/bench_natural.sh build/natural/baseline
sh tools/bench_natural.sh . -DNATURAL_V1
sh ofx/test_metal.sh
sh ofx/test_resolutions.sh
```

The [standalone workload](../tools/bench_natural.cpp) uses the 500T/2383 pair, synthetic linear input and no grain. It times row-parallel CPU plus finishing or fused Metal plus host buffer handling. Each run excludes one warm-up and measures 20 frames. Full-frame finite and absolute error checks happen outside each timing. The process peak includes prior workload allocations and is cumulative. Other verification tasks were running concurrently. Do not treat the timing difference as an isolated cost estimate.

| Contract | Size | Path | Median ms | p95 ms | Peak MiB |
| --- | --- | --- | ---: | ---: | ---: |
| Legacy | 1080p | CPU | 158.934 | 175.431 | 77.0 |
| Legacy | 1080p | Metal | 14.246 | 18.909 | 132.8 |
| Legacy | UHD | CPU | 679.875 | 761.911 | 370.2 |
| Legacy | UHD | Metal | 42.119 | 46.290 | 560.0 |
| Natural | 1080p | CPU | 219.817 | 234.050 | 77.0 |
| Natural | 1080p | Metal | 16.118 | 19.575 | 132.7 |
| Natural | UHD | CPU | 841.165 | 954.083 | 370.1 |
| Natural | UHD | Metal | 42.856 | 48.212 | 560.0 |

The maximum absolute CPU-to-Metal difference for each colour workload was 5.96e−7. Separate signed Natural kernel probes at 127×81 measured 5.96e−7 RGB and 3.31e−6 DNS or less. These tests are specific to their input sets.

UHD Metal already exceeds the 41.67 ms budget for 24 fps at the median. Host decoding, caching, spatial passes, multiple nodes and sustained thermal behaviour still require measurement. Profile transfer and dispatch separately before attempting lower precision. Keep the float64 Python RGB reference and the existing native parity gate. No real-time playback claim.
