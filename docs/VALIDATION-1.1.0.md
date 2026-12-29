# CHROMA 1.1.0 source checkpoint

This source candidate is separate from the published 1.0.1 downloads. No production-signed installer is attached. The OpenFX IDs remain unchanged. The public source includes nine effects, 32 creative choices for Studio and Lab, the existing workflows and the DCTL generators. See [preset controls](Factory-Looks.md) and [Resolve placement](Resolve-Stage-Setup.md).

The macOS candidate ran in Resolve Studio 21.1 on Apple M1 Pro. The reference chart, 13 portrait comparisons and decoded HD and UHD exports matched the previous reference outputs. YRGB, managed YRGB, ACEScc and ACEScct matched after reopening. A 48-frame serial-node ProRes export took 6.46 s at HD and 23.17 s at UHD from an HD source. These are export measurements. Sustained playback at the project frame rate remains unverified.

The Metal colour path reuses one shared buffer up to UHD size. In a standalone Natural colour test the median changed from 13.17 to 6.93 ms at HD and 39.95 to 26.70 ms at UHD against the previous allocator. Each path ran 20 timed frames. Larger formats exceed the reuse limit. Grain, spatial processing, host display and decoding were excluded. No real-time guarantee.

Windows and Linux builds were cross-compiled only. Intel host execution, production signing, notarisation and independent clean-machine testing are outstanding. Do not rely on release availability until the signed packages are verified.
