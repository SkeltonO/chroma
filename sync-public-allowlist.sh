#!/bin/bash
# CHROMA Public Repository Sync — Deterministic Export Allowlist
# Replaces merge-based sync with explicit allowlist export
# Run from /Users/osamazassir/PROJECTS/Plugins/filmlab

set -euo pipefail

PRIVATE_REPO_ROOT="$(pwd)"
PUBLIC_REPO="SkeltonO/chroma"
TEMP_DIR="/tmp/chroma-public-export-$(date +%s)"
SYNC_COMMIT="${1:-HEAD}"

echo "=== CHROMA Public Export (Allowlist) ==="
echo "Source: $PRIVATE_REPO_ROOT"
echo "Target: $PUBLIC_REPO"
echo "Commit: $SYNC_COMMIT"
echo "Temp dir: $TEMP_DIR"
echo ""

# Explicit allowlist — only these paths are exported to public
# Paths are relative to repo root
ALLOWLIST=(
    # Core source
    "filmlab/"
    "ofx/"
    "packaging/"
    
    # Build/packaging tools (essential only)
    "tools/build_cross.sh"
    "tools/check_dctl_sync.py"
    "tools/check_factory_catalogue.py"
    "tools/check_resolve_install.py"
    "tools/check_transfer_contract.py"
    "tools/factory.py"
    "tools/factory_consistency.py"
    "tools/factory_smoke.py"
    "tools/gen_stocks.py"
    "tools/make_guide.py"
    "tools/make_presets.py"
    "tools/package_release.py"
    "tools/package_premiere.py"
    "tools/package_qa7.py"
    "tools/run_tests.py"
    "tools/verify_premiere.py"
    
    # Generated assets (committed to repo)
    "dctl/"
    "factory/looks.json"
    "presets/"
    "powergrades/production/"
    "powergrades/architectures/"
    "powergrades/manifests/manifest.json"
    "powergrades/pipeline-profiles/profiles.json"
    
    # Documentation (public only)
    "README.md"
    "CHANGELOG.md"
    "LICENSE"
    "NOTICE"
    "SECURITY.md"
    "docs/250D-Reference.md"
    "docs/ARCHITECTURE.md"
    "docs/COLOUR_MANAGEMENT_CONTRACT.md"
    "docs/COMPANION_DCTLS.md"
    "docs/DNS_GRADING_BRIDGE.md"
    "docs/FILMLAB_FULL_AUDIT.md"
    "docs/FNWS_SPECIFICATION.md"
    "docs/Factory-Looks.md"
    "docs/FilmLab-Guide.pdf"
    "docs/IMAGE_FORMATION_ARCHITECTURE.md"
    "docs/IMAGE_QUALITY_BENCHMARK.md"
    "docs/IMPLEMENTATION_STATUS.md"
    "docs/LOOK_DEVELOPMENT_VALIDATION.md"
    "docs/MIGRATION_GUIDE.md"
    "docs/NATURAL_EXTRACTION.md"
    "docs/NATURAL_EXTRAS.md"
    "docs/NUMERICAL_TOLERANCES.md"
    "docs/OPTICS_AND_TEXTURE_VALIDATION.md"
    "docs/PERFORMANCE_REPORT.md"
    "docs/PHOTO_EXCHANGE.md"
    "docs/REFERENCE_PRODUCT_MATRIX.md"
    "docs/RENDERING_CONTRACT.md"
    "docs/RESOLVE_DELTA.md"
    "docs/RESOLVE_VALIDATION_GUIDE.md"
    "docs/Resolve-Stage-Setup.md"
    "docs/SPECTRAL_CALIBRATION_REPORT.md"
    "docs/SPLIT_CALIBRATION.md"
    "docs/STOCK_PROVENANCE_REPORT.md"
    "docs/colour-science.md"
    "docs/digital-negative-space.md"
    "docs/plates/"
    "docs/reference-controls.md"
    
    # Configuration
    ".github/workflows/"
    ".gitignore"
    "build.sh"
    "install.sh"
    "install.ps1"
    "install.cmd"
    
    # Build scripts (source, not artifacts)
    "premiere/build.sh"
    "premiere/CST.cpp"
    "premiere/CST.r"
    "premiere/Grain.cpp"
    "premiere/Grain.r"
    "premiere/frame.h"
    "premiere/element_recipes.h"
    "premiere/grade.h"
    "premiere/preset.h"
    "premiere/process.inc"
    "premiere/stage.h"
    "premiere/stage.inc"
    "premiere/studio.inc"
    "premiere/test_cst.cpp"
    "premiere/test_bundle.cpp"
    "premiere/test_ui.h"
)

# Files explicitly denied (even if they match allowlist patterns)
DENYLIST=(
    "premiere/append_stage.py"
    "premiere/debug_stage.py"
    "premiere/fix_stage.py"
    "premiere/test_preset.cpp"
    "premiere/test_frame.cpp"
    "premiere/test_simple.txt"
    "premiere/test_stages.cpp"
    "premiere/test_write.txt"
    "premiere/stages.sh"
    "premiere/studio.sh"
    "premiere/camera_reference.sh"
    "premiere/STATUS.md"
    "premiere/CST.cpp.patch"
    "docs/final-evaluation/"
    "docs/releases/"
    "tools/gen_metal.py.bak"
    "ofx/src/test_pixel.mm.bak"
)

# Create temp directory
mkdir -p "$TEMP_DIR"
cd "$TEMP_DIR"

# Initialize public repo
git init -q
git config user.name "CHROMA Sync Bot"
git config user.email "chroma-sync@users.noreply.github.com"

# Add remote
git remote add origin "https://github.com/$PUBLIC_REPO.git"
git fetch origin main --depth=1 -q

# Create export commit from allowlist
echo "Exporting allowlisted files from $SYNC_COMMIT..."

# Use git archive to export only allowlisted paths
cd "$PRIVATE_REPO_ROOT"
git archive --format=tar "$SYNC_COMMIT" -- "${ALLOWLIST[@]}" | (cd "$TEMP_DIR" && tar -xf -)

# Remove denylisted files that may have been included via directory patterns
for pattern in "${DENYLIST[@]}"; do
    rm -f "$TEMP_DIR/$pattern"
done

# Verify export
echo ""
echo "=== Export Summary ==="
find "$TEMP_DIR" -type f | wc -l | xargs echo "Files exported:"
du -sh "$TEMP_DIR" | xargs echo "Total size:"

# Check for any private patterns that leaked
echo ""
echo "=== Private Pattern Scan ==="
LEAKED=0
for pattern in ".chroma-run" "research" "personal-looks" "premiere-archive" "build" "handoff" "CHROMA_V" "_TASKS" "_STATUS" "debug_" "test_" "fix_" "*.log" "*.tmp" ".DS_Store" "*.pyc" "__pycache__"; do
    if find "$TEMP_DIR" -name "$pattern" -o -path "*/$pattern/*" 2>/dev/null | grep -q .; then
        echo "⚠️  LEAKED: $pattern"
        find "$TEMP_DIR" -name "$pattern" -o -path "*/$pattern/*" 2>/dev/null | head -5
        LEAKED=1
    fi
done

if [ $LEAKED -eq 0 ]; then
    echo "✅ No private patterns detected in export"
fi

# Check for hardcoded absolute paths (excluding comments)
echo ""
echo "=== Hardcoded Path Scan ==="
if grep -r "/Users/" "$TEMP_DIR" --include="*.py" --include="*.sh" --include="*.md" --include="*.cpp" --include="*.h" 2>/dev/null | grep -v ".git" | grep -v "^\s*#" | head -10; then
    echo "⚠️  Hardcoded absolute paths found in export"
else
    echo "✅ No hardcoded absolute paths in export"
fi

# Stage and commit
cd "$TEMP_DIR"
git add -A

if git diff --cached --quiet; then
    echo ""
    echo "No changes from public main — export is identical"
    exit 0
fi

git commit -m "chore: sync public export from chroma-dev@$(cd "$PRIVATE_REPO_ROOT" && git rev-parse --short "$SYNC_COMMIT")"

echo ""
echo "=== Export Commit Created ==="
git log --oneline -1

echo ""
echo "=== Next Steps ==="
echo "1. Review export: cd $TEMP_DIR && git status"
echo "2. Compare with public main: git diff origin/main"
echo "3. Push to public: git push origin HEAD:main"
echo ""
echo "Temp directory: $TEMP_DIR"