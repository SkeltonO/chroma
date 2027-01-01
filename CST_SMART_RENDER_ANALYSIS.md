# CHROMA v1.2.0 — Premiere CST Smart Render Analysis

## Executive Summary

The CST (Color Space Transform) effect in CHROMA v1.2.0 declares support for Premiere's Smart Render API (`PF_OutFlag2_SUPPORTS_SMART_RENDER`) and implements a `PF_Cmd_SMART_RENDER` handler. However, the implementation has several correctness issues that may cause incorrect behavior or host rejection.

## Build Integration Verification

**✅ CST.cpp is included in production build**
- `premiere/build.sh` line 31: `clang++ ... premiere/CST.cpp -o "$dir/MacOS/CHROMACST"`
- The CHROMACST.plugin is built and codesigned as part of the standard release process
- Verified in release-staging/v1.2.0/CHROMACST.plugin

## Smart Render Implementation Analysis

### Current Implementation (CST.cpp lines 69-135)

```cpp
PF_Err smartRender(PF_InData* in, PF_OutData* out, PF_ParamDef** params, PF_LayerDef* output,
                   const PF_PixelFormatSuite1* suite, void* extra) {
    auto *sr = static_cast<PF_SmartRenderExtra*>(extra);
    const bool bypass = params[Bypass]->u.bd.value;
    const float amount = params[Amount]->u.fs_d.value;
    if (bypass || amount == 0.f) {
        return PF_Err_NONE;  // ❌ Missing PF_SmartRenderFlag_DO_NOT_RENDER
    }
    PF_EffectWorld *input_world = nullptr, *output_world = nullptr;
    if (auto err = sr->cb->checkout_layer_pixels(in->effect_ref, 0, &input_world)) return err;
    if (auto err = sr->cb->checkout_output(in->effect_ref, &output_world)) return err;
    // ... transform logic ...
    convert(...);  // ❌ Return value not checked
    return PF_Err_NONE;
}
```

### Issues Identified

| # | Issue | Severity | Description |
|---|-------|----------|-------------|
| 1 | Missing `PF_SmartRenderFlag_DO_NOT_RENDER` | **High** | When bypass or amount==0, the handler returns `PF_Err_NONE` without setting `sr->out_flags |= PF_SmartRenderFlag_DO_NOT_RENDER`. The earlier patch (CST.cpp.patch) included this flag. Without it, Premiere may still attempt to render the effect, wasting CPU/GPU cycles. |
| 2 | No pixel format validation in `smartRender` | **High** | The `dispatch` function (line 39-41) validates `PrPixelFormat_BGRA_4444_32f` for both source and destination. `smartRender` assumes the format is correct without verification. If Premiere passes a different format, memory corruption may occur. |
| 3 | No parameter range validation in `smartRender` | **Medium** | `dispatch` validates `input` (0-14) and `outputSpace` (0-5) indices. `smartRender` uses them directly without bounds checking. |
| 4 | `convert()` return value ignored | **Medium** | The `convert()` function returns `bool` (success/failure). `smartRender` ignores this and always returns `PF_Err_NONE`. Conversion failures (invalid strides, OOB access) are silently swallowed. |
| 5 | No pre-render / render discrimination | **Medium** | Smart Render callbacks can be invoked for pre-render (scrubbing, preview) and final render. The implementation doesn't check `sr->quality` or `sr->mode` to adapt behavior. |
| 6 | Missing `checkout_layer_pixels` for additional inputs | **Low** | CST only has one input layer (Source, index 0). This is correct for current parameter set. |
| 7 | Exception handling only in `EffectMain` wrapper | **Low** | `smartRender` is called from within a try-catch in `EffectMain`. This is correct. |

### Bypass and Amount = 0 Behavior

**Current behavior**: Returns `PF_Err_NONE` early without setting `PF_SmartRenderFlag_DO_NOT_RENDER`.

**Expected behavior** (per Premiere SDK and earlier patch):
```cpp
if (bypass || amount == 0.f) {
    sr->out_flags |= PF_SmartRenderFlag_DO_NOT_RENDER;
    return PF_Err_NONE;
}
```

**Test evidence** (from handoff.md): "CST bypass twice exact, removed vs bypass max 2 of 255, 358333/2073600 RGBA samples changed" — suggests bypass was tested but the flag may not have been verified.

### Native Host Dispatch Evidence

**Premiere 26.5.4 Smart Render dispatch**: 
- Premiere Pro 26.x supports `PF_Cmd_SMART_RENDER` for effects that declare `PF_OutFlag2_SUPPORTS_SMART_RENDER`
- The host calls `PF_Cmd_SMART_RENDER` during timeline rendering when the effect can be rendered in-place
- No evidence found in this codebase of automated host dispatch verification
- The test harness (`test_cst.cpp`) only tests `PF_Cmd_GLOBAL_SETUP`, `PF_Cmd_PARAMS_SETUP`, `PF_Cmd_RENDER` — **not** `PF_Cmd_SMART_RENDER`

### Parameter Checkout/Check-in and Output Checkout

- ✅ Uses `sr->cb->checkout_layer_pixels(in->effect_ref, 0, &input_world)` for source layer
- ✅ Uses `sr->cb->checkout_output(in->effect_ref, &output_world)` for destination
- ✅ Returns checkout errors immediately
- ⚠️ No corresponding `checkin` calls — Premiere SDK may handle this automatically on callback return

### Error Propagation

- ✅ Checkout errors propagated via early return
- ❌ `convert()` failure not propagated
- ❌ Transform lambda exceptions caught only at `EffectMain` level (returns `PF_Err_INTERNAL_STRUCT_DAMAGED`)

### Pixel Format Validation

- ✅ `GLOBAL_SETUP` restricts to `PrPixelFormat_BGRA_4444_32f`
- ✅ `RENDER` path validates via `suite->GetPixelFormat()`
- ❌ `SMART_RENDER` path **does not validate** pixel format

## Comparison with Grain Effect

Grain.cpp **does not** declare `PF_OutFlag2_SUPPORTS_SMART_RENDER` and has no `PF_Cmd_SMART_RENDER` handler. This is correct for a grain effect that requires frame-accurate temporal randomness.

## Recommendations

### Option 1: Fix Smart Render Implementation (Recommended if Smart Render is desired)

Apply minimal fixes to `premiere/CST.cpp`:

1. Add `PF_SmartRenderFlag_DO_NOT_RENDER` for bypass/amount==0
2. Add pixel format validation in `smartRender`
3. Add parameter range validation in `smartRender`
4. Check `convert()` return value
5. Add test coverage for `PF_Cmd_SMART_RENDER` in `test_cst.cpp`

### Option 2: Remove Smart Render Capability (Recommended if unsupported/defective)

If Smart Render cannot be reliably verified or is causing issues:

1. Remove `PF_OutFlag2_SUPPORTS_SMART_RENDER` from `out_flags2`
2. Remove `PF_Cmd_SMART_RENDER` handler from `EffectMain`
3. Remove `smartRender()` function
4. Update CHANGELOG.md to document removal of advertised Smart Render capability

### Option 3: Defer to Patch Release

If owner approval is required for any change:
- Document findings in this analysis
- Prepare fix as a separate PR for v1.2.1
- Do not modify v1.2.0 production build

## Conclusion

**Confirmed CST Smart Render defects**: 4 (issues #1-4 above)
**Latent/Unverified**: 2 (issues #5-6)

The Smart Render implementation is **incomplete and potentially unsafe** in its current form. The most critical issue is the missing `PF_SmartRenderFlag_DO_NOT_RENDER` flag for bypass/zero-amount cases, which was present in the earlier patch but lost in the final implementation.

**Recommendation**: Given the constraints (no hotfix without owner approval, no new features), prepare a minimal fix PR for v1.2.1 that either:
1. Corrects the Smart Render implementation (Option 1), or
2. Removes the Smart Render capability declaration (Option 2)

The decision depends on whether Premiere 26.5.4 actually dispatches `PF_Cmd_SMART_RENDER` for this effect type and whether the performance benefit justifies the maintenance burden.