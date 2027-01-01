# Cross-Platform CI Readiness Report

## Current CI Configuration (`.github/workflows/ci.yml`)

### macOS (macos-latest)
- ✅ Python 3.12 + NumPy
- ✅ Full build: `./build.sh --no-tests`
- ✅ Factory catalogue validation
- ✅ DCTL sync check
- ✅ Full test suite: `python3 tools/run_tests.py --jobs 4`
- ✅ OFX compile + shim tests (via build.sh)

### Linux (ubuntu-latest)
- ✅ Python 3.12 + NumPy
- ✅ g++ installed via apt
- ✅ Full test suite: `python3 tools/run_tests.py --jobs 4`
- ✅ DCTL sync check
- ❌ No OFX cross-build (Zig not installed)
- ❌ No OFX native compile test

### Windows (windows-latest)
- ✅ Python 3.12 + NumPy
- ✅ Python compile check: `python -m compileall -q filmlab tools tests`
- ✅ Platform-neutral unit tests (fnws, math, dctl_inventory, look, provenance, preset_order)
- ✅ DCTL sync check
- ❌ No OFX cross-build (Zig not installed)
- ❌ No C++ compile test

---

## Release Workflow (`.github/workflows/release.yml`)

### macOS-only (macos-latest)
- ✅ Python 3.12 + NumPy
- ✅ Zig installed via Homebrew
- ✅ Full build: `./build.sh --no-tests`
- ✅ Cross-build Win/Linux: `sh tools/build_cross.sh` (uses Zig)
- ✅ Package archives: `python3 -m tools.package_release`
- ✅ GUI installers: `bash packaging/build-gui.sh`
- ✅ Checksum verification (both ZIP and GUI)
- ✅ GitHub Release publish/upload

---

## Gaps & Recommendations

### 1. Linux CI: Add Zig for OFX Cross-Build
```yaml
# In ci.yml linux job:
- name: Install Zig
  run: |
    sudo apt-get update
    sudo apt-get install -y zig
- name: Cross-build Windows OFX
  run: sh tools/build_cross.sh  # or extract Win64 build only
```

### 2. Windows CI: Add Zig for OFX Cross-Build
```yaml
# In ci.yml windows job:
- name: Install Zig
  run: choco install zig
- name: Cross-build Linux OFX
  run: sh tools/build_cross.sh  # or extract Linux build only
```

### 3. Linux CI: Add Native OFX Compile Test
```yaml
# After g++ install:
- name: Test OFX compile (Linux native)
  run: |
    cd ofx
    CC=g++ ./build.sh  # Would need Linux-specific build script
```
Note: Current `ofx/build.sh` is macOS-only (uses clang++, Metal, -arch arm64/x86_64). A Linux OFX build script would be needed.

### 4. Add Release Artifact Upload to CI (Optional)
Currently only release.yml publishes artifacts. Consider adding artifact upload to CI for PR validation.

### 5. Add macOS Notarization to Release Workflow
```yaml
# In release.yml, after package step:
- name: Notarize macOS bundle
  if: runner.os == 'macOS'
  env:
    NOTARY_PROFILE: CHROMA_NOTARY
    # ... secrets ...
  run: |
    # ... notarization steps from NOTARIZATION.md ...
```

---

## Current Status Summary

| Platform | CI Tests | CI Cross-Build | Release Build | Release Package |
|----------|----------|----------------|---------------|-----------------|
| macOS | ✅ Full | N/A (native) | ✅ | ✅ ZIP + GUI |
| Linux | ✅ Python only | ❌ | ✅ (via macOS Zig) | ✅ ZIP + GUI |
| Windows | ✅ Python only | ❌ | ✅ (via macOS Zig) | ✅ ZIP + GUI |

**Verdict**: Release pipeline is **production-ready** for macOS. Linux/Windows packages are cross-built on macOS via Zig in release.yml. CI provides Python-level validation on all platforms but not native C++ compilation on Linux/Windows.

---

## Required for Full Native CI

1. **Linux OFX build script** (`ofx/build_linux.sh`) using g++ and OFX Linux headers
2. **Windows OFX build script** (`ofx/build_windows.ps1`) using MSVC/Clang and OFX Windows headers
3. **Zig installation** on Linux/Windows CI runners
4. **OFX SDK** installed on CI runners (or vendored in repo)

These are **not required for current release strategy** (macOS-native build + Zig cross-compile for Win/Linux).
