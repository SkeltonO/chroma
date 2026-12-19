# Security

What this project ships, what it can touch, and what it deliberately cannot do.

## Resolve components

The OpenFX bundle is native code loaded into the host process. It uses host
image buffers, CPU workers and optional Apple Metal shaders. The renderer
validates image bounds and strides and falls back to CPU when Metal is
unavailable. A native memory error could still affect Resolve. Set
`FILMLAB_DISABLE_METAL=1` before launch to troubleshoot GPU problems.

The separate DCTL files are text shaders compiled by Resolve. Regenerate
them from the source with `./build.sh`. The OpenFX headers retain their
BSD-3-Clause license in `ofx/LICENSE.md`.

## The Python tooling

The Python tools use NumPy and a bundled subset of defusedxml 0.7.1.

| Concern | Status |
| --- | --- |
| Network access | Loopback only, and only in `python3 -m filmlab panel`: a `ThreadingHTTPServer` bound to `127.0.0.1` on port 8765. No remote HTTP client, no telemetry. |
| Panel writes | The panel can save a look to the `.json` path you type, save/load/delete presets in `presets/`, and render thumbnails in memory. Every request must carry the exact loopback `Host`, pass the `Origin` check, and (for POST) include the per-run random `X-FilmLab-Token` embedded in the page plus `Content-Type: application/json`. Cross-site requests, DNS rebinding and non-JSON form posts are refused with 403; bodies are capped at 1 MiB. Responses carry CSP, `nosniff`, `X-Frame-Options: DENY` and `no-referrer` headers, and HTML interpolations are escaped. |
| Telemetry | None. No analytics, no phone-home, no usage counter. |
| Auto-update | None. Nothing modifies itself or fetches anything at runtime. |
| Shell execution | `python3 -m filmlab doctor` runs `subprocess.run(["/usr/libexec/PlistBuddy", ...])` with a fixed argument list to read the plugin version; no shell, no user-controlled arguments. The panel opens your browser with `webbrowser.open`. Dev-only scripts under `tools/` (e.g. `bench_ofx_load.py`) may invoke local build binaries. |
| Dynamic code | None. No `eval`, `exec`, `compile`, `pickle`, or `marshal`. |
| File writes | The output path you name, panel saves to the `.json` path you type, presets in `presets/`, and installer backups/copies. |
| Data files | Looks are JSON, parsed with `json.load` and then read field by field; names are restricted to one line of printable ASCII. Unknown keys are ignored; a missing key raises rather than silently defaulting. |

The one script that touches the network is `reference/fetch-datasheets.sh`, and
it is a separate shell script you run by hand. It downloads PDFs from
manufacturer domains (plus one mirror for Ilford), verifies each file's SHA-256
against the values recorded in `reference/SOURCES.md`, and deletes any file
that does not match.

## Input handling

**PNG reader** (`filmlab/png.py`)

- Chunk CRCs are verified; a corrupted file is rejected rather than decoded to
  garbage.
- Colour type and bit depth are checked; unsupported variants raise with a
  message that names the problem instead of a `KeyError`.
- Files are capped at 512 MiB, images at 100 million pixels, and decompression
  at the exact bytes the header declares (with a 512 MiB ceiling), so a
  few-KB decompression bomb cannot exhaust memory.
- Truncated data raises instead of silently producing a short image.
- Filters 0–4 are implemented to the PNG spec and covered by a test that
  compares against a straightforward reference implementation.

**PDF reader** (`filmlab/pdftext.py`)

Reads datasheets you already have on disk. It decompresses content streams and
extracts text operators. Each stream is inflated with a 64 MiB ceiling and the
file is capped at 256 MiB, so a compression bomb raises/skips instead of
exhausting memory. It does not execute JavaScript, resolve embedded files, or
follow external references — those features of the PDF format are simply not
implemented. Avoid untrusted documents even with these limits.

**Pixel input** (`filmlab/pipeline.py`)

- Shape is validated.
- Non-finite input (NaN, infinity) raises instead of propagating into a black
  pixel.
- Output is clamped to 0..1 before display encoding.

**LUT files** (`filmlab/lut.py`)

- LUT sizes must be 2–256, row counts must match `size³`, and domain/values must
  be finite with `DOMAIN_MAX > DOMAIN_MIN`.

## Installers

`install.sh` (macOS/Linux), `install.ps1` and the `install.cmd` wrapper
(Windows) copy the bundle, DCTLs and guide, verify what landed, back up a
previous install, and leave modified DCTLs in place on uninstall. They refuse to
install from symlinks/reparse points inside the source bundle or DCTLs, unlink
destination links before copying, check for admin rights before deleting
anything on uninstall, and never pipe arguments through a shell. `install.cmd`
invokes PowerShell by absolute path and accepts only its four known switches.

## Files and dependencies

XMP presets are limited to 4 MiB. The bundled defusedxml parser rejects DTDs, entity declarations and external references. Only open files from sources you trust.

Release ZIPs include native binaries. Check the SHA-256 file on the release
page before installing. Checksums detect corruption and do not establish
publisher identity. The optional panel and CLI require Python and NumPy.

## Reporting

Report security concerns privately to the repository maintainer. Include the
platform, FilmLab version and affected component. Do not attach client footage,
credentials or identifying information.
