# CHROMA in DaVinci Resolve

Start in a duplicate timeline. For a single integrated grade, use Light, Studio or Lab once. Match the effect input to the pixels Resolve supplies at that node. Check whether project colour management already applies the output transform.

## Place a look once

- **Timeline** keeps input and balance on the clips. Put the shared look on the timeline before any output transform.
- **Full clip** puts the look in the clip’s look layer between shot preparation and finishing.
- **Group** puts common input preparation in Pre-Clip, shot balance on the clip, and the look in Post-Clip. Reserve the timeline for delivery.

For a clip or Post-Clip group, select the target graph first. Use **Apply Active Layer** with the matching recipe still. Verify the node labels in the target graph. A successful scripting return can leave layer one changed instead.

**Timeline caution for Resolve 21.1** — Applying a clip-authored recipe still directly to a timeline can clear the timeline graph. Work in a duplicate project. Apply the still to a temporary clip layer. In an empty timeline graph create one serial node for each source node in the same order. Copy each source node to its corresponding target individually. Disable the temporary source nodes before comparing. Check labels, effects and scopes after reopening. These steps cover the serial recipe chain. They do not transfer the surrounding layer structure or parallel mixers.

Check the [preset scope](Factory-Looks.md) and match each recipe’s actual output to the downstream path. A look that already delivers Rec.709 needs no second display transform.

## Negative Space

Set **Chain position** explicitly. Auto uses Scene input. Resolve does not tell this effect what its neighbours do.

| Chain position | Required signal and behaviour |
| --- | --- |
| Scene input | Select the actual input encoding. The effect decodes it, applies exposure and balance, grades in FNWS and converts to the selected output. |
| After input decode | Supply linear DaVinci Wide Gamut RGB. Input decoding is skipped. Exposure, balance and output conversion still apply. |
| FNWS working | Supply FNWS code values. Density, contrast, saturation, hue and printer lights operate in place. Exposure, balance and input/output conversions are skipped. |
| Between negative and print, After print, Display referred | Pass-through. Move the grade upstream if you need Negative Space adjustments. |

For the modular grade, normalize to scene-linear Rec.709, then select **Scene input**, **Scene-linear Rec.709** input and **Linear Rec.709** output on Negative Space. Choose **Scene-linear** on Negative. Feed Negative into Print without a display transform in between. For Master Laboratory use Lab in place of the Negative and Print pair. Verify the signal with a grey ramp, a complexion sample and highlights before saving the grade.

The pipeline profiles describe intended signals. For ARRI LogC4 or PQ sources, use an explicit upstream conversion to a supported Negative Space input. A PQ delivery needs a separate, verified output path.

## Native PowerGrades

The six architectures and twelve production recipes are JSON build instructions. Their metadata does not establish Resolve import or render compatibility. [PowerGrade workflows](../powergrades/docs/workflows.md) maps the Foundation, Film Stock and Utility collections, the default Resolve workflow, clip-level grading, timeline looks, group Pre-Clip input transforms, group Post-Clip looks and the ten Film Elements starting configurations to those existing recipes. Run `python3 -m tools.powergrade_workflows` for a local resolved index and `python3 -m tools.factory_consistency` for preset agreement.

Placement follows the stages: one input conversion (clip or group Pre-Clip), shot balance on the clip, the CHROMA film look on the clip or group Post-Clip or serial timeline, optional texture and Film Elements on the finished look node, and one downstream output transform. Film Elements controls are opt-in (`feEnabled` defaults off) and belong on a combined Studio or Lab node; confirm the Film Elements group and page on a fresh node with a confirmed 1.1.0 candidate.

1. In a clean test project, recreate a recipe on a reference clip. Check effect versions, stock choices, node order and colour management. Save a still in a PowerGrade album.
2. Export that still from the Gallery. Keep the resulting DRX and companion image together with matching base names. Use cleared reference footage for distribution.
3. In a second clean project with the same settings, import the still into the Gallery, apply it to a duplicate clip and check every node for missing effects. Compare a render against the same source frame and settings before release. Record the Resolve build and CHROMA version.
4. Keep live-project stills private. No native import or round trip has been verified here.
