# T-112: DNS Integration Recommendation

## Question

Should the density/negative-space (DNS) stage be integrated into particular rendering modes rather than remaining an unrelated optional effect?

## Current state

DNS (Digital Negative Space, 81-band spectral) is implemented as an optional effect:
- `spectral` flag on Params / processing modes
- CPU uses FP64 for spectral sums; Metal uses 4 wavelengths per vector, 80 bands + 1
- Available in OFX Negative and Print stages
- Not available in DCTL (DCTLs can't read neighbouring pixels, but DNS is per-pixel so it could work — needs evaluation)
- 81-band tables in `dns_tables.h`

## Analysis

### Arguments FOR integration into Natural rendering mode

1. DNS provides physically-based spectral simulation — aligns with "colour science integrity" priority
2. Natural v1 already opts into signed/scene-referred processing — DNS is a natural extension
3. Prevents users from accidentally combining incompatible stages

### Arguments AGAINST integration

1. Backward compatibility: DNS is optional, adding it to Natural by default would change existing Natural renders
2. Performance: 81-band spectral integration is expensive (~4-8x CPU cost vs RGB)
3. Not all stocks have measured spectral data — most are approximations
4. DNS requires user to opt in explicitly (current behavior)

## Recommendation

**Keep DNS as an optional effect, do not integrate into Natural by default.**

Rationale:
- Section 03 requires backward compatibility: "Preserve the Natural rendering mode and existing legacy modes. Do not silently change previously graded projects."
- Section 06: "Where reliable measurements are unavailable, retain an honest classification or exclude the stock from the validated catalogue." Most stocks lack spectral data.
- Performance priority: DNS is expensive; making it default would hurt real-time playback.

### Controlled integration path

Add `dns` as an explicit render-mode option (not default):
- Natural v1 + DNS opt-in: `natural_v1=True, spectral=True` — physically-based spectral natural rendering
- Document clearly that DNS is optional and not all stocks have spectral data
- DCTL: evaluate adding DNS support (per-pixel, no neighbour access needed)

### Evidence

- `ofx/src/dns_tables.h` — 81-band spectral tables
- `filmlab_core.h::transmitBands()` — spectral integration (FP64 CPU, Metal vectorized)
- `filmlab/pipeline.py` — `spectral` parameter threaded through chain()

## Status

PENDING — no code change recommended. Document as decision.
