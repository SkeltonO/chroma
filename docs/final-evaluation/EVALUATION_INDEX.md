# Independent review · CHROMA 1.1.0

Start with [status](FINAL_STATUS.md), [requirements](IMPLEMENTATION_MATRIX.md) and [release holds](KNOWN_LIMITATIONS.md). The checkpoint identifies the source candidate. It does not indicate an approved installer.

- [Measured performance](PERFORMANCE_REPORT.md) and [benchmark data](benchmarks.json)
- [Colour evidence](COLOR_INTEGRITY_REPORT.md), [host matrix](HOST_VALIDATION.md), [test output](tests.log)
- [Factory and personal preset guide](PRESET_CATALOGUE.md), [photography metadata](photography.json)
- [Repository provenance](REPOSITORY_SYNC.md), [hash manifest](DELIVERABLE_MANIFEST.json), [rollback instructions](../../release/checkpoints/CHROMA-1.1.0.md)
- [Build and installation guidance](../../packaging/QA7.md), [OFX entry points](../../ofx/src/filmlab_ofx.cpp), [Metal dispatch](../../ofx/src/metal_pixel.mm), [preset handling](../../ofx/src/factory.h)

Use `python3 tools/run_tests.py` for the private regression suite. Reproduce the isolated loader checks from the repository root with `python3 docs/final-evaluation/isolated-recheck.py` when the original backup, local ZIP and loader binary are present. The local build paths in the manifest refer to the QA machine. Client footage is not part of the evaluation bundle.
