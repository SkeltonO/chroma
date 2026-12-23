# Phase 2 — Engine Consolidation Plan (T-201 through T-206)

## T-201: Establish shared rendering contracts between Python and C++ core

### Current state
- Python engine (`filmlab/pipeline.py`) and C++ core (`ofx/src/filmlab_core.h`) already share math formulas
- T-101 changes were applied to both in parallel
- DCTL (`filmlab/dctl.py`) is a third implementation transcribed from the same math

### What to do
1. Document the exact contract: every parameter in `pipeline.chain()` maps to a field in `Params` struct
2. Verify the mapping is complete (no silent mismatches)
3. Add a shared header/comment block that both files reference as "source of truth"

### Evidence location
- `filmlab/pipeline.py::chain()` signature
- `ofx/src/filmlab_core.h::Params` struct

---

## T-202: Backend parity — CPU vs Metal vs DCTL

### Current state
- `test_ofx_parity.py` compiles C++ core and compares against Python engine — 5e-4 tolerance
- `test_dctl_agreement.py` re-evaluates DCTL shader in numpy — 2e-5 tolerance
- Metal (`filmlab_metal.*`) not yet compared against CPU
- DCTL cannot run on this machine (no GPU)

### What to do
1. Add Metal parity test (if Metal available on this Mac)
2. Add HDR values, negative RGB, wide-gamut samples to parity probes
3. Document float32-appropriate tolerances per operation
4. Test deterministic rendering across backends

### Tolerances (proposed)
- Default scenarios: 1e-5 (float32 vs float64)
- Steepest cases (layer gamma + print aim): 5e-4 (third of one code value in 10-bit)
- DCTL: 2e-5 (5-decimal codegen rounding)
- Metal: TBD, likely 1e-4

---

## T-203: Establish justified numerical tolerances per operation

### What to do
1. For each operation (curve, calibrate, crosstalk, grain, halation, MTF, soft_highlight, natural_display), define max acceptable error
2. Document why each tolerance is justified (perceptual, numerical, or code-value based)
3. Do NOT apply a single arbitrary Delta E threshold to unrelated domains

---

## T-204: Avoid manually duplicated colour science logic

### Current state
- `pipeline.py` (Python), `filmlab_core.h` (C++), `dctl.py` (DCTL template) all implement the same math
- Some duplication is unavoidable (different languages), but formulas must be identical

### What to do
1. Audit all three implementations for formula drift
2. Ensure any future change touches all three
3. Consider generating DCTL from Python constants (already done via `dctl.build()`)

---

## T-205: Determinism validation

### What to do
1. Verify seeded stochastic effects produce identical results with same seed
2. Grain uses `np.random.default_rng(seed)` in Python, hash-based lattice in C++
3. Verify seeded determinism where required
4. Statistical equivalence for non-seeded runs

---

## T-206: Document unsupported backends

### What to do
1. CUDA: not implemented, document as unsupported
2. OpenCL: not implemented, document as unsupported
3. CPU: fully supported
4. Metal: supported on Apple Silicon
5. DCTL: supported in Resolve (GPU shader)

---

## Phase 2 completion criteria

- [ ] T-201: Rendering contracts documented
- [ ] T-202: Backend parity tests pass (CPU vs Metal vs DCTL)
- [ ] T-203: Numerical tolerances documented per operation
- [ ] T-204: No formula drift across implementations
- [ ] T-205: Determinism validated
- [ ] T-206: Unsupported backends documented
- [ ] G3 gate: Supported rendering backends pass parity requirements
