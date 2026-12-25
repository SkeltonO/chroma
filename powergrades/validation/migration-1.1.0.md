# CHROMA 1.1.0 Migration Notes

## Backward compatibility
- Existing saved grades load unchanged — OFX parameter persistence preserves all original values.
- New Light instances use deeper defaults (contrast 1.15, midtone 0.25, chroma 0.10). Existing Light nodes are unaffected.
- FL_Saturation new nodes default to MODE 2 (perceptual). Saved FL_Saturation nodes keep their stored MODE (0 additive, 1 subtractive, or 2 perceptual).
- `preserve_negatives=False` default keeps Legacy mode bit-identical to pre-1.3.0.

## Action required
- Reinstall the CHROMA OFX bundle to pick up FL_Saturation.dctl regeneration and FNWS chain-position controls.
- No project changes needed.

## Version
Engine: 1.0.0 → 1.1.0 (rendering changes justify minor version, not patch)
