# CHROMA v1.1.1 Installer Inventory

## What Gets Installed

### 1. OFX Bundle
**File**: `FilmLab.ofx.bundle` (universal macOS: arm64 + x86_64)

**Contents**:
- `FilmLab.ofx` — Universal binary (9 effects)
- `Info.plist` — Bundle metadata (CFBundleIdentifier: com.filmlab.ofx, Version: 1.1.1)
- `CodeResources` — Code signature resources (ad-hoc signed)

**Effects Included** (9):
| Effect | Bundle ID | Controls |
|--------|-----------|----------|
| CHROMA Lens | com.filmlab.ofx.lens | Optical sim, aperture, diffusion |
| CHROMA Look Development | com.filmlab.ofx.look_dev | Balance, curve, split tone/sat, density, hue, RGB trim |
| CHROMA Negative | com.filmlab.ofx.negative | Exposure, push/pull, H&D, grain, halation, MTF |
| CHROMA Print | com.filmlab.ofx.print | Printer lights, print stock, texture, projection, output |
| CHROMA Negative Space | com.filmlab.ofx.negative_space | FNWS: dedicated neg/print with independent I/O |
| CHROMA Light | com.filmlab.ofx.light | 32 controls |
| CHROMA Studio | com.filmlab.ofx.studio | 94 controls |
| CHROMA Lab | com.filmlab.ofx.lab | 114 controls |
| CHROMA Panel | com.filmlab.ofx.panel | Floating macOS window |

**Install Locations**:
- macOS (system): `/Library/OFX/Plugins/FilmLab.ofx.bundle` (requires admin)
- macOS (user): `~/Library/OFX/Plugins/FilmLab.ofx.bundle`
- Windows: `C:\Program Files\Common Files\OFX\Plugins\FilmLab.ofx.bundle`
- Linux: `/usr/OFX/Plugins/FilmLab.ofx.bundle` (or `/usr/lib/OFX/Plugins`)

---

### 2. DCTL Library (257 files)
**Source**: `dctl/*.dctl` (flat) + `dctl/Core/`, `dctl/FL_Tools/`, `dctl/Looks/`, `dctl/Stocks/` (mirrors)

**Categories**:
| Category | Count | Description |
|----------|-------|-------------|
| By-stage | 3 | FilmLab_NEG, FilmLab_PRINT, FilmLab_GRAIN |
| By-stock | 177 | One per negative@print pair, live sliders |
| Companions: Essentials/NS/Natural | 14 | Core grading tools |
| Companions: Science | 12 | Diagnostics (charts, inspectors, false colour) |
| Companions: Precision | 23 | Advanced grading (curves, split tone, hue, skin, etc.) |
| Special: Tetra / Technicolor 2-Strip | 2 | FL_Tetra, FL_Technicolor_2Strip |
| Transfer/Look DCTLs | 26 | Process III/IV transfers, creative looks |

**Install Locations**:
- macOS: `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/`
- Windows: `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT\`
- Linux: `~/.local/share/DaVinciResolve/LUT/`

---

### 3. Factory Looks
**File**: `factory/looks.json` (32 looks)

**Installed to**: CHROMA data folder → appears in Studio/Lab "Factory Looks & Presets" menu

**Features per look**:
- Intensity control (0-100%)
- Two application modes: Replace / Blend
- Stock locks (negative, print, both)
- Texture locks (grain, halation, both)
- Reset to defaults
- Preset file support (.flpreset)

---

### 4. PowerGrades (12 production + 6 architectures)
**Files**:
- `powergrades/production/01-natural.json` through `12-calibration.json`
- `powergrades/architectures/*.json` (6 node architectures)
- `powergrades/manifests/manifest.json` (manifest with metadata)
- `powergrades/pipeline-profiles/profiles.json` (pipeline profiles)

**Installed to**: CHROMA data folder → PowerGrades accessible via Resolve

---

### 5. Presets (28 film look presets)
**Files**: `presets/*.json` (28 presets including z-look-01 through z-look-15, portra-400, vision3-*, etc.)

**Installed to**: CHROMA data folder → Available in all OFX effects via Preset menu

---

### 6. Documentation
**Files**:
- `FilmLab-Guide.pdf` (3.8 MB) — Photographic grading guide with labelled comparisons
- `README.md` — Quick start and reference
- `LICENSE` — Apache-2.0
- `NOTICE` — Third-party notices (OpenFX BSD-3-Clause, defusedxml)
- `docs/*.md` — 22 Markdown references

**Install Locations**:
- macOS: `~/Library/Application Support/CHROMA/`
- Windows: `%LOCALAPPDATA%\CHROMA\`
- Linux: `~/.local/share/CHROMA/`

---

### 7. Companion Tools (macOS only)
**Files**:
- `install.sh` — Main installer script
- `tools/sync_resolve_dctls.py` — Sync DCTLs to Resolve system LUT folder
- `tools/sync_split_calibration.py` — Transfer split calibration between grades
- `build/FilmLabWindow` — Compiled macOS panel binary
- Python source: `filmlab/*.py`, `presets/*.json`

**Install Locations** (under CHROMA data folder → `Tools/`):
- `Tools/sync_resolve_dctls.py`
- `Tools/FilmLabWindow`
- `Tools/filmlab/`, `Tools/presets/`, `Tools/filmlab/_defusedxml/`
- `Tools/CHROMA Panel.command` (launcher)

---

### 8. Installer Scripts
**Files**:
- `install.sh` — macOS/Linux (supports --user, --dry-run, --uninstall)
- `install.ps1` — Windows PowerShell (supports -User, -Uninstall)
- `install.cmd` — Windows CMD wrapper
- `packaging/Install CHROMA.command` — macOS GUI launcher
- `packaging/setup.run` — Linux GUI launcher
- `packaging/setup.cmd` / `setup.ps1` — Windows GUI launcher

---

## Package Contents by Platform

### macOS ZIP (`CHROMA-v1.1.1-macOS-universal.zip`)
```
CHROMA-v1.1.1/
├── FilmLab.ofx.bundle/
├── dctl/ (257 files)
├── docs/ (22 .md + FilmLab-Guide.pdf)
├── factory/looks.json
├── powergrades/ (production + architectures + manifests + profiles)
├── presets/ (28 .json)
├── install.sh
├── install.ps1
├── install.cmd
├── README.md
├── LICENSE
├── NOTICE
├── CHANGELOG.md
└── packaging/Install CHROMA.command
```

### Windows ZIP (`CHROMA-v1.1.1-Windows-x64.zip`)
Same structure, OFX bundle is `cross/Win64/FilmLab.ofx.bundle`

### Linux tar.gz (`CHROMA-v1.1.1-Linux-x86-64.tar.gz`)
Same structure, OFX bundle is `cross/Linux-x86-64/FilmLab.ofx.bundle`

### macOS GUI (.pkg)
Installs to system locations via `pkgbuild`:
- `/Library/OFX/Plugins/FilmLab.ofx.bundle`
- `~/Library/Application Support/CHROMA/` (DCTLs, docs, tools, factory looks, powergrades, presets)

### Windows GUI (`Setup.zip`)
Extracts to folder with `setup.cmd`/`setup.ps1` for guided install

### Linux GUI (`Setup.tar.gz`)
Extracts to folder with `setup.run` for guided install

---

## Verification

All packages include `SHA256SUMS.txt` (ZIP) or `GUI-SHA256SUMS.txt` (GUI).

```bash
# Verify ZIP package
cd CHROMA-v1.1.1
shasum -a 256 -c SHA256SUMS.txt

# Verify GUI package
cd build/gui-1.1.1
shasum -a 256 -c GUI-SHA256SUMS.txt
```

---

## Uninstall

```bash
# macOS/Linux
./install.sh --uninstall

# Windows PowerShell
powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall
```

Removes: OFX bundle (if installed by this installer), DCTLs, docs, tools, factory looks, powergrades, presets from CHROMA data folder.
