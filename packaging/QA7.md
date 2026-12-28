# CHROMA 1.1.0 local test build for DaVinci Resolve on macOS

This binary candidate includes nine OpenFX effects for Apple Silicon and Intel and 54 optional CHROMA DCTL tools. The build is ad hoc signed. Developer ID signing and notarisation are outstanding. Only Apple Silicon has been exercised in Resolve for this candidate. Stock interpretations are creative models. Independent calibration remains open. Resolve workflow tests use the existing project transforms. Check input and output transforms on your own footage.

Open Factory Looks & Presets on a new instance. Studio and Lab include 32 creative choices. Workflow selections can change shot settings. Lens, Diffusion and Look Development list effect presets. Negative Space uses file presets. All nine support preset files. Keep existing .flpreset files and personal folders backed up. The old menu parameters remain for project compatibility.

Quit Resolve and back up the previous FilmLab.ofx.bundle outside all OFX scan paths. Copy the whole bundle to /Library/OFX/Plugins/ and keep only one copy there. Restart Resolve and search the Color page effects for CHROMA. If macOS blocks loading, restore your backup and wait for the signed build.

For optional DCTL tools, use Open LUT Folder in Resolve's Color Management settings. Back up existing tools outside the scanned folder. Install each tool once, preserving any previously referenced paths, and refresh the list. Apply tools through the DCTL effect. Keep legacy files used by saved projects.

To roll back, quit Resolve, remove only the files added by this package, restore replaced files from backup and reopen Resolve. Test on a copy of your project before saving.
