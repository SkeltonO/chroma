# Three-strip dye transfer

Use a fresh CHROMA Studio or Lab node after camera conversion and shot balance. In Preset files, choose the matching Three-strip file and click Load preset. Both snapshots expect and return DaVinci Wide Gamut / Intermediate. Keep one downstream display transform. Loading a snapshot replaces node values, so save any adjustments first.

For an existing node, select **Film and Print → Rendering mode → Technicolor 3-strip (estimated)** to change only the process. In QA6 the combined stock selector also offers both Technicolor processes. Choosing a regular stock exits dye transfer. Leaving the process through Rendering mode recalls the default negative, so save the previous grade first. It uses a fixed reference for supporting calculations and bypasses the normal stock curves. Do not stack this combined process with another Negative and Print pair. F06 in the split collection is a separate creative recipe.

The model estimates three colour records, applies a contrast-dependent inverse relief response and combines cyan, magenta and yellow absorption in optical density. Exposure moves the records together. Start with contrast at 1.0, then adjust print saturation and texture. The model is a creative interpretation. The filter responses and transfer characteristics have no historical measurement claim.

The Studio and Lab snapshots were saved and reloaded with the native OFX test host. In Resolve, switching Lab to the mode and repeating a 1080 × 1920 frame produced identical RGB48 samples. The inspector test used the mode directly. Import of the two new snapshot files through Resolve's file chooser remains unverified.
