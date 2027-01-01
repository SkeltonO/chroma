#!/bin/bash
# CHROMA Public Repository Preflight Check
# Validates that no private development artifacts, disposable scripts,
# backup files, duplicate release staging, or unintended binaries are present
# Run from the public repository root (SkeltonO/chroma)

set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$REPO_ROOT"

echo "=== CHROMA Public Repository Preflight Check ==="
echo "Repository: $REPO_ROOT"
echo ""

VIOLATIONS=0
WARNINGS=0

# Color codes
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m'

violation() {
    echo -e "${RED}❌ VIOLATION:${NC} $1"
    VIOLATIONS=$((VIOLATIONS + 1))
}

warning() {
    echo -e "${YELLOW}⚠️  WARNING:${NC} $1"
    WARNINGS=$((WARNINGS + 1))
}

pass() {
    echo -e "${GREEN}✅ PASS:${NC} $1"
}

# 1. Check for private development directories
echo "--- Private Development Artifacts ---"
for dir in ".chroma-run" "research" "personal-looks" "premiere-archive" "build" ".filmlab-run" "looks" "reference/datasheets" "private-photo" "secure" "_quarantine"; do
    if [ -e "$dir" ]; then
        violation "Private directory present: $dir"
    fi
done

# 2. Check for handoff and status files
for pattern in "handoff*.md" "*_TASKS.json" "*_STATUS.json" "CHROMA_V*.md" "FINAL_RELEASE_STATE.md" "CI_READINESS_REPORT.md" "INSTALLER_INVENTORY.md" "PUBLIC_REPO_SYNC_AUDIT.md" "EXECUTION_LEDGER.md" "COORDINATION_SCIENTIFIC_VALIDATION.md"; do
    if ls $pattern 2>/dev/null | grep -q .; then
        violation "Private metadata file present: $pattern"
    fi
done

# 3. Check for disposable debug scripts in root
echo ""
echo "--- Disposable Scripts ---"
for script in debug_*.py test_*.py fix_*.py extract_*.py replace_*.py check_*.py apply_*.py; do
    if ls $script 2>/dev/null | grep -q .; then
        violation "Disposable script in repo root: $script"
    fi
done

# 4. Check for debug/test/fix scripts in premiere/
if [ -d "premiere" ]; then
    for script in premiere/debug_*.py premiere/test_*.py premiere/fix_*.py premiere/append_*.py; do
        if ls $script 2>/dev/null | grep -q .; then
            violation "Disposable script in premiere/: $script"
        fi
    done
fi

# 5. Check for backup/temporary files
echo ""
echo "--- Backup/Temporary Files ---"
for pattern in "*.bak" "*.tmp" "*.log" "*.swp" "*~" ".DS_Store" "*.pyc" "__pycache__"; do
    if find . -name "$pattern" -not -path "./.git/*" 2>/dev/null | grep -q .; then
        violation "Backup/temporary file present: $pattern"
    fi
done

# 6. Check for oversized files (>10MB)
echo ""
echo "--- Oversized Files ---"
while IFS= read -r file; do
    size=$(stat -f%z "$file" 2>/dev/null || stat -c%s "$file" 2>/dev/null)
    if [ "$size" -gt 10485760 ]; then
        violation "Oversized file (>10MB): $file ($(numfmt --to=iec $size 2>/dev/null || echo "$size bytes"))"
    fi
done < <(find . -type f -not -path "./.git/*" 2>/dev/null)

# 7. Check for duplicate release staging
echo ""
echo "--- Release Staging Duplication ---"
if [ -d "release-staging" ]; then
    versions=$(ls -1 release-staging/ 2>/dev/null | wc -l)
    if [ "$versions" -gt 1 ]; then
        warning "Multiple release versions in release-staging/: $versions"
    fi
    # Check for binaries in release-staging that shouldn't be in source tree
    if find release-staging -name "*.plugin" -o -name "*.bundle" -o -name "*.zip" -o -name "*.pkg" -o -name "*.dylib" -o -name "*.so" 2>/dev/null | grep -q .; then
        warning "Release artifacts in release-staging/ (should be in GitHub Releases only)"
    fi
fi

# 8. Check for generated binaries in source tree
echo ""
echo "--- Generated Binaries in Source ---"
for pattern in "*.plugin" "*.bundle" "*.dylib" "*.so" "*.dll" "*.exe" "*.o" "*.a"; do
    if find . -name "$pattern" -not -path "./.git/*" -not -path "./release-staging/*" 2>/dev/null | grep -q .; then
        violation "Generated binary in source tree: $pattern"
    fi
done

# 9. Check for hardcoded absolute paths
echo ""
echo "--- Hardcoded Absolute Paths ---"
if grep -r "/Users/" . --include="*.py" --include="*.sh" --include="*.md" --include="*.cpp" --include="*.h" --include="*.json" --not -path "./.git/*" 2>/dev/null | grep -v "release-staging" | head -5 | grep -q .; then
    violation "Hardcoded absolute paths found in source files"
    grep -r "/Users/" . --include="*.py" --include="*.sh" --include="*.md" --include="*.cpp" --include="*.h" --include="*.json" --not -path "./.git/*" 2>/dev/null | grep -v "release-staging" | head -5
fi

# 10. Check for credentials/secrets
echo ""
echo "--- Credential Scan ---"
CRED_PATTERNS=(
    "AKIA[0-9A-Z]{16}"           # AWS Access Key
    "ghp_[0-9a-zA-Z]{36}"        # GitHub Personal Access Token
    "gho_[0-9a-zA-Z]{36}"        # GitHub OAuth Token
    "ghu_[0-9a-zA-Z]{36}"        # GitHub User Token
    "ghs_[0-9a-zA-Z]{36}"        # GitHub Server Token
    "ghr_[0-9a-zA-Z]{36}"        # GitHub Refresh Token
    "sk_live_[0-9a-zA-Z]{24}"    # Stripe Live Key
    "sk_test_[0-9a-zA-Z]{24}"    # Stripe Test Key
    "-----BEGIN.*PRIVATE KEY-----" # Private keys
    "password\s*=\s*[\"'][^\"']{8,}[\"']" # Hardcoded passwords
    "api_key\s*=\s*[\"'][^\"']{16,}[\"']" # API keys
)

for pattern in "${CRED_PATTERNS[@]}"; do
    if grep -rE "$pattern" . --not -path "./.git/*" 2>/dev/null | head -1 | grep -q .; then
        violation "Potential credential leak detected (pattern: $pattern)"
    fi
done

# 11. Check for required public files
echo ""
echo "--- Required Public Files ---"
REQUIRED_FILES=(
    "README.md"
    "LICENSE"
    "CHANGELOG.md"
    "SECURITY.md"
    ".github/workflows/ci.yml"
    ".github/workflows/release.yml"
    "build.sh"
    "install.sh"
    "filmlab/__init__.py"
    "ofx/src/filmlab_ofx.cpp"
    "dctl/FL_Chroma.dctl"
)

for file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$file" ]; then
        violation "Required public file missing: $file"
    else
        pass "Required file present: $file"
    fi
done

# 12. Check .gitignore coverage
echo ""
echo "--- .gitignore Coverage ---"
GITIGNORE_PATTERNS=(
    "build/"
    "release-staging/"
    "*.log"
    "*.tmp"
    ".DS_Store"
    "__pycache__/"
    "*.pyc"
    "handoff*.md"
    "*_TASKS.json"
    "*_STATUS.json"
    "CHROMA_V*.md"
    "research/"
    "personal-looks/"
    "premiere-archive/"
    "debug_*"
    "test_*"
    "fix_*"
)

for pattern in "${GITIGNORE_PATTERNS[@]}"; do
    if ! grep -q "^$pattern$" .gitignore 2>/dev/null; then
        warning ".gitignore missing pattern: $pattern"
    fi
done

# Summary
echo ""
echo "=== Preflight Summary ==="
echo -e "Violations: ${RED}$VIOLATIONS${NC}"
echo -e "Warnings:   ${YELLOW}$WARNINGS${NC}"

if [ $VIOLATIONS -gt 0 ]; then
    echo -e "${RED}❌ PREFLIGHT FAILED${NC} — $VIOLATIONS violation(s) must be fixed before public sync"
    exit 1
elif [ $WARNINGS -gt 0 ]; then
    echo -e "${YELLOW}⚠️  PREFLIGHT PASSED WITH WARNINGS${NC} — $WARNINGS warning(s) should be reviewed"
    exit 0
else
    echo -e "${GREEN}✅ PREFLIGHT PASSED${NC} — No violations or warnings"
    exit 0
fi