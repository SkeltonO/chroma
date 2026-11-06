# Security

What this project ships, what it can touch, and what it deliberately cannot do.

## The plugin is a text file

The Resolve plugin is a `.dctl`: plain text containing a C-like function that
Resolve compiles and runs on the GPU. DCTL has no API for files, sockets,
processes, environment variables or dynamic loading. There is no `include`, no
`exec`, and no way to reach outside the pixel being computed. The only inputs
are the image and the slider values.

That is the whole security argument for the Resolve side, and it is a
structural one rather than a promise: **a DCTL cannot exfiltrate a frame, open
a port, or write a file, because the language has no way to express any of
those.** The generated files in `build/dctl/` are reproducible from
`filmlab/stocks.py` — diff them against a fresh build if you want to check that
nothing was inserted by hand.

Generated files are:

- ASCII only, no binary payloads, no base64 blobs
- no `#include`, no external symbols beyond Resolve's documented maths builtins
- regenerable: `python3 -c "from filmlab import dctl, stocks; [dctl.write(n, f'build/dctl/{n}.dctl') for n in stocks.STOCKS]"`

## The OFX plugin

The OFX build is native code, so the argument is different from the DCTL and
worth stating plainly rather than implying.

What it does: reads two image buffers the host hands it, writes one, and calls
the host only through the OFX suites (`OfxPropertySuite`, `OfxImageEffectSuite`,
`OfxParameterSuite`). There is no `dlopen`, no `dlsym` at runtime, no socket, no
`fopen`, no `system`, no environment access, and no thread that outlives the
render call.

What that means in practice:

- It cannot read a file you did not give it, because it never opens one.
- It cannot phone home, because there is no network call in the source.
- It cannot persist anything between sessions, because it keeps no state.
- The only input it trusts is the host: image pointers, row strides, bounds and
  parameter values. Bounds are used to index, and the render window is clamped
  by the host before it reaches the plugin.

Residual risk, stated honestly: it is a native shared library loaded into
Resolve's process, so a memory-safety bug in it is a crash or worse. That is why
the maths is in a header with no allocation, why every buffer is a
`std::vector` sized from the render window, and why C++ exceptions are caught
before they can cross the C boundary back into the host.

Builds are reproducible: `./ofx/build.sh` compiles `ofx/src/` with the system
compiler and vendors nothing but the OFX headers, which are BSD-3 and checked
in under `ofx/include/`.

## The Python tooling

`filmlab/` is stdlib plus numpy. No other runtime dependency.

| Concern | Status |
| --- | --- |
| Network access | None. There is no `socket`, `urllib`, `requests`, or HTTP client anywhere in `filmlab/`. |
| Telemetry | None. No analytics, no phone-home, no usage counter. |
| Auto-update | None. Nothing modifies itself or fetches anything at runtime. |
| Shell execution | None. No `subprocess`, `os.system`, or `os.popen`. |
| Dynamic code | None. No `eval`, `exec`, `compile`, `pickle`, or `marshal`. |
| File writes | Only the output path you name. |
| Data files | Looks are JSON, parsed with `json.load` and then read field by field. Unknown keys are ignored; a missing key is a `KeyError`, not a default. |

The one script that touches the network is `reference/fetch-datasheets.sh`, and
it is a separate shell script you run by hand. It only downloads PDFs from
manufacturer domains.

## Input handling

**PNG reader** (`filmlab/png.py`)

- Chunk CRCs are verified; a corrupted file is rejected rather than decoded to
  garbage.
- Colour type and bit depth are checked; unsupported variants raise with a
  message that names the problem instead of a `KeyError`.
- Dimensions are bounded and decompression is capped at the exact byte count
  the header declares, so a few-KB decompression bomb cannot exhaust memory.
- Truncated data raises instead of silently producing a short image.
- Filters 0–4 are implemented to the PNG spec and covered by a test that
  compares against a straightforward reference implementation.

**PDF reader** (`filmlab/pdftext.py`)

Reads datasheets you already have on disk. It decompresses content streams and
extracts text operators. It does not execute JavaScript, resolve embedded files,
or follow external references — those features of the PDF format are simply not
implemented. A hostile PDF can at worst produce nonsense text or raise an
exception.

**Pixel input** (`filmlab/pipeline.py`)

- Shape is validated.
- Non-finite input (NaN, infinity) raises instead of propagating into a black
  pixel.
- Output is clamped to 0..1 before display encoding.

## Supply chain

`numpy` is the only third-party runtime dependency, and it is a widely audited
package. Everything else — PNG encode/decode, PDF text extraction, the
optimiser, the colour maths — is in this repository, readable in full, with no
compiled or generated blobs.

No prebuilt binaries, no wheels, no `.so` files, no minified code.

## What is out of scope

- **Premiere Pro** has no pure-math pixel path without Adobe's PrSDK and a full
  Xcode install. Nothing here ships a Premiere binary, so there is nothing to
  audit on that side yet.
- **The host application itself.** If Resolve is compromised, this plugin is not
  the reason. It cannot increase Resolve's own attack surface because it adds no
  I/O of any kind.
- **Malicious input images.** A crafted PNG or PDF can make the tool slow or
  make it raise. It cannot make it execute code, because nothing in the read
  path evaluates input.

## Reporting

If you find a way to make this tool execute code, escape the process, write
outside the output path, or contact the network, that is a serious bug and worth
reporting before anything else. The same applies to any generated `.dctl` that
differs from a fresh build of the source.
