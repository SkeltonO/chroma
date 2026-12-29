# CHROMA 1.1.0 source checkpoint

The installed macOS candidate passed reference comparisons. Production distribution remains on hold. The validated implementation is the tree at 35a72f1, retained byte for byte by the private main reconciliation at 0a52f12. The public source now includes the same bounded Metal allocator, processing code, factory menu and generated DCTLs. No new colour calibration, lower precision path or preview substitution was introduced.

The performance delta is against the older public allocator. It is not a further speed increase over the already installed candidate. See [measurements](PERFORMANCE_REPORT.md), [platforms](HOST_VALIDATION.md) and [open gates](KNOWN_LIMITATIONS.md).
