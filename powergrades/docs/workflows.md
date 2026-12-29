# CHROMA workflow architecture

The native library reuses the validated recipes in [production](../production) and
[architectures](../architectures). [workflows.json](../manifests/workflows.json) maps
them to the default Resolve workflow, clip-level grading, timeline looks, group
Pre-Clip input transforms, group Post-Clip looks and Film Elements starting
configurations. Nothing here is a native DRX export, and no host compatibility is
claimed until the checks below are recorded in Resolve.

Run `python3 -m tools.powergrade_workflows > build/resume/workflows.json` for a local
index of resolved nodes, stock groups, recipes and steps. Keep it private. Run
`python3 -m unittest tests.test_powergrade_workflows tests.test_powergrade_collections`
after editing either manifest.

## Collections

| Collection | Contents | Use |
| --- | --- | --- |
| Foundation | Natural (Light) and Fidelity (Studio) from Rapid, Essential and Commercial | First choice for a clean starting grade. One CHROMA node plus balance and one trim. |
| Film Stock | Every creative production recipe grouped by its declared `film_stock` value | Browse by negative/print pair or still stock. Stock names describe recipe provenance, not camera profiles. |
| Utility | Calibration, Monochrome and Restoration families, split Negative/Print pairs, ten Film Elements starts, four-layer masters | Diagnostics on a test timeline, modular stages and optical/physical attributes. Never a creative foundation. |

Calibration stays on a test timeline. Film Stock groupings are descriptive; they do
not select a camera encoding. Match input, stock and output per recipe.

## Workflows

| Workflow | Target | What lives there |
| --- | --- | --- |
| Default Resolve | Clip | Balance node, one CHROMA Light or Studio, optional final trim. |
| Clip full depth | Clip colour layer | All production recipes and architectures, including Silver and Master Laboratory. |
| Timeline look | Timeline graph | Shared Studio or Lab look before the single output transform. Recreate serially; never apply a clip-authored recipe directly to a timeline in Resolve 21.1. |
| Group Pre-Clip IDT | Group Pre-Clip | One camera input conversion. Optional Film Negative Space with Chain position explicit. No balance or creative controls. |
| Group Post-Clip look | Group Post-Clip | Shared CHROMA look. Shot balance stays on the clip. Timeline stays for delivery. |
| Film Elements starts | Studio/Lab combined node | Ten `Film Elements / …` recipes on the Film Elements page. |

## Film Elements starting configurations

At baseline `5a0558f`, `ofx/src/element_controls.h` is included by
`ofx/src/filmlab_ofx.cpp` and registers the `feGroup` group, the opt-in `feEnabled`
boolean (default off), the page `pageElements` and the ten `elements::recipes`.
`elements::define` runs for combined Studio and Lab descriptors. The recipes are
also appended to the Workflow preset (`preset`) menu. The installed 1.0.0 bundle
predates that source, which is why an older host build shows no Film Elements
controls. Confirm the installed bundle hash and version before drawing conclusions
about the source. A fresh 1.1.0 candidate must be installed with Resolve closed and
user confirmation; this repository does not install it.

Controls default to off except `feGrain`, `feHalo` and `feMTF`, which reuse the
node's current grain, halation and MTF. `feVignette` is the FL_Vignette linear
AMOUNT (0–1) with its centre, radius, feather and aspect controls; the ten recipe
values are linear amounts. Selecting a recipe sets the relevant `fe*` controls
and shared texture values unless `factoryTextureLock` is on. Film Elements master
enable does not disable existing grain; `feGrain` with `grainOn` uses FL_Grain in
place of the negative density grain stage, while print grain remains independent.
The ten starts, in menu order, are Clean 35mm, 35mm Cinema, 65mm Large Format, 16mm
Documentary, Super 8, Vintage Technicolor, Archival Film, Anamorphic Cinema,
Contemporary Film Scan and Optical Only. The workflow manifest mirrors these names
and the opt-in defaults; the OFX descriptor remains NVIDIA-owned and
`tools.factory_consistency` checks the shared list against
`ofx/src/element_controls.h`.

The 32 creative factory looks remain unchanged and keep their Natural v1 profile.
Their workflow snapshots are the 29 entries in `presets/`. The association is
checked offline by `python3 -m tools.factory_consistency`; it never rewrites an
approved look.

## Generation and verification in Resolve

These steps need Resolve access. NVIDIA owns the host-testing workstream; run them
only after the host is released and without interrupting an active project.

1. Load a confirmed 1.1.0 candidate in a clean test project. Record the bundle path,
   version and SHA-256. Confirm the OFX report lists all nine plugin identifiers.
2. For each still to export, duplicate the timeline and recreate the recipe from
   the local resolved index. Use a fresh node, match stock and signal, then save a
   still in a private PowerGrade album.
3. Export the still from the Gallery. Keep the DRX and companion image together
   with matching base names and the CHROMA version in the label. Do not publish
   live-project stills; Resolve files can include local paths.
4. Import each exported DRX into a second clean project with identical settings.
   Apply it to a duplicate clip, check node labels, effect versions and missing
   effects, compare a rendered frame against the source render, then reopen.
5. For Film Elements, open a fresh Studio or Lab combined node, confirm the Film
   Elements group/page and the ten preset entries, select each start and record
   parameter values, bypass difference and reopen behaviour.
6. For timeline and group workflows, follow the target-graph cautions in
   [Resolve-Stage-Setup.md](../../docs/Resolve-Stage-Setup.md) and check that no
   look or output transform is applied twice.

Record the Resolve build, CHROMA version, still name, labels, source frame, render
comparison and reopen result per entry. Until that evidence exists, every entry
here is prepared and host-unverified.
