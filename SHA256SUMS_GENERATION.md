# SHA256SUMS Generation Infrastructure

## Overview

CHROMA v1.1.1 uses automated SHA256 checksum generation for all release artifacts. Two checksum files are produced:
- `SHA256SUMS.txt` — For original ZIP packages (macOS, Windows, Linux)
- `GUI-SHA256SUMS.txt` — For GUI installers (.pkg, Setup.zip, Setup.tar.gz)

## Generation Pipeline

### 1. Original ZIP Packages (tools/package_release.py)

```python
# In package_release.py, after creating each platform ZIP:
checksums = []
for platform, folder in [('macOS-universal', 'ofx'), ('Windows-x64', 'cross/Win64'), ('Linux-x86_64', 'cross/Linux-x86-64')]:
    archive = out / f'{root}-{platform}.zip'
    # ... create ZIP ...
    checksums.append(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n')

# Also for Natural extras:
archive = out / f'{root}-Natural-extras.zip'
# ... create ZIP ...
checksums.append(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n')

# Write checksums file
(out / 'SHA256SUMS.txt').write_text(''.join(checksums))
```

**Output**: `build/releases/CHROMA-v1.1.1/SHA256SUMS.txt`

**Format** (standard shasum format):
```
<sha256-hex>  <filename>
<sha256-hex>  <filename>
```

### 2. GUI Installers (packaging/build-gui.sh)

```bash
# After building .pkg, Setup.zip, Setup.tar.gz:
(cd "$out" && shasum -a 256 *.pkg *.zip *.tar.gz >GUI-SHA256SUMS.txt)
```

**Output**: `build/gui-1.1.1/GUI-SHA256SUMS.txt`

## Verification

### Automated (release.yml)
```yaml
- name: Verify checksums
  run: |
    (cd build/releases/CHROMA-* && shasum -a 256 -c SHA256SUMS.txt)
    (cd build/gui-* && shasum -a 256 -c GUI-SHA256SUMS.txt)
```

### Manual
```bash
# Verify ZIP packages
cd build/releases/CHROMA-v1.1.1
shasum -a 256 -c SHA256SUMS.txt

# Verify GUI packages
cd build/gui-1.1.1
shasum -a 256 -c GUI-SHA256SUMS.txt
```

### End User
```bash
# After downloading release assets:
shasum -a 256 -c SHA256SUMS.txt
```

## Current Status (v1.1.1)

**ZIP Checksums** (`build/releases/SHA256SUMS.txt`):
```
e5e71bb3136124c29eada46c0d47ecb386713ecd33286fdb1b7254f6ee783159  CHROMA-v1.1.0-macOS-universal.zip
a0830ba3e08222640a3dde81d264d8bbe0daab1f13dcac043cc839764efdddd52  CHROMA-v1.1.0-Windows-x64.zip
5c752458bcea7a87392ab16e8efc90cbfc5a7b232ea1b69d3dd49055cba4a21a  CHROMA-v1.1.0-Linux-x86-64.tar.gz
```

**Note**: Current checksums are for v1.1.0. v1.1.1 ZIP packages need to be generated via full release pipeline.

**GUI Checksums**: Not yet generated (requires `packaging/build-gui.sh` run).

## Files Involved

| File | Purpose |
|------|---------|
| `tools/package_release.py` | Generates ZIP packages + SHA256SUMS.txt |
| `packaging/build-gui.sh` | Builds GUI installers + GUI-SHA256SUMS.txt |
| `.github/workflows/release.yml` | CI: runs both + verifies checksums |
| `build/releases/CHROMA-v*/SHA256SUMS.txt` | ZIP checksums (published to release) |
| `build/gui-*/GUI-SHA256SUMS.txt` | GUI checksums (published to release) |

## Checksum Algorithm

- **Algorithm**: SHA-256 (FIPS 180-4)
- **Tool**: `shasum -a 256` (macOS) / `sha256sum` (Linux) / `Get-FileHash -Algorithm SHA256` (PowerShell)
- **Format**: `<hex>  <filename>` (space-space separator, compatible with `shasum -c`)

## Security Notes

- SHA-256 is collision-resistant (no known practical collisions)
- Checksums protect against corruption/tampering in transit
- Not a substitute for code signing/notarization
- Published alongside artifacts on GitHub Releases (HTTPS)
- Users should verify before installing

## Automation Checklist

- [ ] `package_release.py` generates SHA256SUMS.txt for all ZIPs
- [ ] `build-gui.sh` generates GUI-SHA256SUMS.txt for all GUI installers
- [ ] `release.yml` verifies both before upload
- [ ] Both checksum files uploaded to GitHub Release
- [ ] README.md documents verification command
