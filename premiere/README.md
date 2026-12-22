# Premiere prototype

This directory does not provide an installable Adobe plug-in. The host callback requires Adobe Effect SDK headers and a full Xcode environment. Its parameter registration, pixel format negotiation, alpha association, timeline behaviour and export path remain unverified. Do not load this prototype into a production host.

Run the standalone test from the repository root.

```sh
premiere/test_float.sh -fsanitize=address,undefined -fno-sanitize-recover=all
```

The tested boundary is straight-alpha float RGB with independent signed byte strides. Each pointer addresses the first logical row. RGB is either linear Rec.709 or sRGB. The test covers colour and monochrome stocks, untouched alpha, row padding, negative input stride, invalid stride rejection and a halation smoke test. It compares non-spatial pixels against the shared core at a tolerance of 1e-6. The test cannot verify the memory format supplied by Adobe.

Before any host trial, negotiate the actual pixel format, validate buffer extents and confirm premultiplication. Replace the placeholder stock menu, verify persistent parameter IDs, and test both Premiere and Media Encoder. Record SDK and host builds, sequence space, transfer function, bit depth, alpha, keyframes, bypass and export results.
