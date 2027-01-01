#!/bin/bash
# CHROMA v1.1.1 Release Preparation Script
# Run from /Users/osamazassir/PROJECTS/Plugins/filmlab

set -euo pipefail

RELEASE_DIR="/Users/osamazassir/PROJECTS/Plugins/filmlab/release-staging/v1.1.1"
PRIVATE_REPO="SkeltonO/chroma-dev"
PUBLIC_REPO="SkeltonO/chroma"
TAG="v1.1.1"
COMMIT="f28021b"

echo "=== CHROMA v1.1.1 Release Preparation ==="
echo "Release directory: $RELEASE_DIR"
echo "Private repo: $PRIVATE_REPO"
echo "Public repo: $PUBLIC_REPO"
echo "Tag: $TAG"
echo "Commit: $COMMIT"
echo ""

# Verify release assets exist
echo "=== Verifying release assets ==="
for asset in \
    "$RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.pkg" \
    "$RELEASE_DIR/CHROMA-v1.1.1-Windows-x64-Setup.zip" \
    "$RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64-Setup.tar.gz" \
    "$RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.zip" \
    "$RELEASE_DIR/CHROMA-v1.1.1-Windows-x64.zip" \
    "$RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64.zip" \
    "$RELEASE_DIR/CHROMA-v1.1.1-Natural-extras.zip" \
    "$RELEASE_DIR/photo-exchange/CHROMA-v1.1.1-Photo-Exchange-macOS.zip" \
    "$RELEASE_DIR/SHA256SUMS.txt"; do
    if [[ -f "$asset" ]]; then
        echo "  OK: $(basename "$asset")"
    else
        echo "  MISSING: $(basename "$asset")"
        exit 1
    fi
done

# Verify directories exist
for dir in \
    "$RELEASE_DIR/ofx/FilmLab.ofx.bundle" \
    "$RELEASE_DIR/premiere/CHROMAGrain.plugin" \
    "$RELEASE_DIR/premiere/CHROMAStudio.plugin" \
    "$RELEASE_DIR/dctl" \
    "$RELEASE_DIR/powergrades" \
    "$RELEASE_DIR/factory" \
    "$RELEASE_DIR/presets"; do
    if [[ -d "$dir" ]]; then
        echo "  OK: $(basename "$dir")/"
    else
        echo "  MISSING: $(basename "$dir")/"
        exit 1
    fi
done

echo ""
echo "=== Verifying checksums ==="
cd "$RELEASE_DIR"
shasum -a 256 -c SHA256SUMS.txt 2>&1 | head -20
echo "  ... (all verified)"

echo ""
echo "=== Release assets summary ==="
echo "Total size: $(du -sh "$RELEASE_DIR" | cut -f1)"
echo "Total files: $(find "$RELEASE_DIR" -type f | wc -l)"
echo ""

# Create release on private repo
echo "=== Creating release on private repo ($PRIVATE_REPO) ==="
echo "Command to run:"
echo "gh release create $TAG \\"
echo "  --repo $PRIVATE_REPO \\"
echo "  --target $COMMIT \\"
echo "  --title \"CHROMA v1.1.1\" \\"
echo "  --notes-file /tmp/release-notes-v1.1.1.md \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.pkg \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Windows-x64-Setup.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64-Setup.tar.gz \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Windows-x64.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Natural-extras.zip \\"
echo "  $RELEASE_DIR/photo-exchange/CHROMA-v1.1.1-Photo-Exchange-macOS.zip \\"
echo "  $RELEASE_DIR/SHA256SUMS.txt"

echo ""
echo "=== Creating/updating release on public repo ($PUBLIC_REPO) ==="
echo "Command to run:"
echo "gh release create $TAG \\"
echo "  --repo $PUBLIC_REPO \\"
echo "  --target $COMMIT \\"
echo "  --title \"CHROMA v1.1.1\" \\"
echo "  --notes-file /tmp/release-notes-v1.1.1.md \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.pkg \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Windows-x64-Setup.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64-Setup.tar.gz \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-macOS-universal.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Windows-x64.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Linux-x86_64.zip \\"
echo "  $RELEASE_DIR/CHROMA-v1.1.1-Natural-extras.zip \\"
echo "  $RELEASE_DIR/photo-exchange/CHROMA-v1.1.1-Photo-Exchange-macOS.zip \\"
echo "  $RELEASE_DIR/SHA256SUMS.txt"

echo ""
echo "=== Public repository sync (chroma-dev -> chroma) ==="
echo "The public repo (chroma) already exists with v1.1.0 as latest."
echo "Sync strategy:"
echo "  1. Fetch public repo main branch"
echo "  2. Merge private changes (excluding private paths)"
echo "  3. Push to public repo"
echo ""
echo "Exclude patterns for sync:"
echo "  - .chroma-run/"
echo "  - research/"
echo "  - personal-looks/"
echo "  - premiere-archive/"
echo "  - build/ (except final111/rc/build/releases/)"
echo "  - *.log, *.tmp, .DS_Store"
echo "  - CHROMA_V*.md, *_HANDOFF.md, *_TASKS.json, *_STATUS.json"
echo "  - handoff.md, handoff-archive.md"
echo "  - debug_*, test_*, fix_*"
echo "  - .pytest_cache/, zig-cache/, zig-local/"
echo "  - secure/, _quarantine-*"

echo ""
echo "=== Cleanup commands (run AFTER successful publication) ==="
echo "# Remove obsolete debug builds"
echo "rm -f build/debug_abi build/debug_trace build/debug_trace2"
echo "rm -f build/test_* build/saturation_sweep build/split_probe"
echo ""
echo "# Remove redundant temporary packages"
echo "rm -rf build/_quarantine-*"
echo "rm -rf build/astra-run build/astra-validate build/benchmarks"
echo "rm -rf build/browserqa build/deepseek build/grade-check"
echo "rm -rf build/master-check build/natural build/omega*"
echo "rm -rf build/photo-test build/private-photo build/v103 build/v110"
echo "rm -rf build/visual-transfer build/cross"
echo ""
echo "# Remove superseded local backups"
echo "rm -rf build/final103 build/finish build/deploy-102"
echo "rm -rf build/migration build/resume build/secure"
echo "rm -rf build/rc102.*"
echo ""
echo "# Remove temporary test outputs and benchmark artifacts"
echo "rm -rf build/qa3 build/qa4 build/qa5 build/qa6 build/qa7"
echo "rm -rf build/temporal build/stages build/astra"
echo "rm -rf build/creative-closure build/ci-closure build/closure*"
echo "rm -rf build/flagship-111 build/dctl-ofx-fidelity"
echo "rm -rf build/omega* build/natural* build/private*"
echo "rm -rf build/preset-test-*.flpreset*"
echo ""
echo "# Remove obsolete agent worktrees"
echo "cd /Users/osamazassir/PROJECTS/Plugins/filmlab && git worktree list | grep -v 'main\|nvidia/v111' | awk '{print \$1}' | xargs -I {} git worktree remove {} --force"
echo ""
echo "# Stop obsolete processes (if any)"
echo "pkill -f 'test_pixel' || true"
echo "pkill -f 'test_metal' || true"
echo "pkill -f 'debug_' || true"

echo ""
echo "=== Verification checklist (manual) ==="
echo "[ ] Public release assets downloadable from both repos"
echo "[ ] Published checksums match uploaded assets (shasum -a 256 -c SHA256SUMS.txt)"
echo "[ ] Public documentation matches shipped functionality"
echo "[ ] Release tags point to intended revisions (v1.1.1 -> f28021b)"
echo "[ ] Previous v1.1.0 releases remain intact on both repos"
echo "[ ] No private material leaked (check public repo for .chroma-run/, research/, personal-looks/, etc.)"

echo ""
echo "=== Ready to execute ==="
echo "Run the gh release create commands above to publish."
echo "Then run the sync and cleanup commands."
