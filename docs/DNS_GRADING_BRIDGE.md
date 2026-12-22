# DNS grading bridge v1

This optional pair gives Resolve grading tools a positive working range around the neutral density reference. The existing [direct DNS connection](digital-negative-space.md) remains available. Generate the examples with `python3 tools/gen_dns_bridge.py`. The files land in `build/natural/bridge`, outside the installed catalogue. Neither the generator nor the tests install DCTLs.

## Node order

1. Negative OFX with DNS enabled, full strength and the correct source encoding.
2. FilmLab_DNS_v1_Enter.dctl.
3. A serial grade starting at identity.
4. FilmLab_DNS_v1_Exit.dctl.
5. Print OFX with DNS enabled, followed by the intended output path.

Keep all connections floating point. Disable automatic conversions between these nodes. Never assign the intermediate values a timeline gamut. Do not use this pair with the original absolute-density chain, a scanned negative, or ordinary camera log. Bypass both DCTLs and the grade together to return to the direct split workflow.

## What moves

In each layer independently, Enter computes `g = 0.5 + D/8` and Exit computes `D = 8(g - 0.5)`. D is the signed base-10 density offset from the negative's reference. The factor eight is a design choice. It places −4…+4 in 0…1 with zero at 0.5 while preserving excursions. These coordinates carry no display primaries. They cannot recover scene light lost to exposure limits or film development.

Use additive channel offsets or a straight curve around 0.5. An additive 0.0125 code change means +0.1 density. Applying it equally to all layers scales model transmission by 10⁻⁰·¹ before print development. Confirm the actual code change with a ramp because tool units vary. A slope around 0.5 changes density contrast. Gain about zero also moves the grey reference. Avoid clipping, legalisation, LUTs limited to 0…1, display transforms and perceptual hue tools that assume image RGB. A raw connection can carry deliberate density arithmetic directly.

## Reproduction

Run `python3 -B -m unittest discover -s tests -p test_dns_bridge.py`. The [test](../tests/test_dns_bridge.py) compiles the emitted arithmetic with a C++ float3 stand-in. It checked 120,001 samples from −6 to +6. Peak absolute error was 4.76837158 × 10⁻⁷ density, consistent with one half float32 spacing near encoded 1.25 multiplied by eight.

For 97 quarter-stop levels from −12 to +12 about 0.18, each with RGB, CMY and neutral probes, the peak absolute change from combined DNS to the bridged split was 8.345 × 10⁻⁷ for 5219 and 5203, and 9.537 × 10⁻⁷ for 5207, each paired with 2383. The regression budget is 10⁻⁵ in pre-projection linear print values, the default numerical agreement scale cited by the [existing parity suite](../tests/test_ofx_parity.py). Tests use the native CPU pixel path without grain, spatial stages or a downstream display transform.

Resolve DCTL compilation, node precision, caches and export remain unverified. Validate by comparing direct split against the identity pair on the same float wedges and plates, with output rendering held fixed. A visible difference or chopped excursions warrants checking automatic transforms and float transport before creative grading.
