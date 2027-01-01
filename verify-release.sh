#!/bin/bash
# CHROMA v1.1.1 Release Verification
# Run after publication to verify everything is correct

set -euo pipefail

PRIVATE_REPO="SkeltonO/chroma-dev"
PUBLIC_REPO="SkeltonO/chroma"
TAG="v1.1.1"

echo "=== CHROMA v1.1.1 Release Verification ==="
echo ""

# Check private repo release
echo "=== Private repo ($PRIVATE_REPO) ==="
gh release view "$TAG" --repo "$PRIVATE_REPO" --json name,tagName,targetCommitish,assets --jq '. | {name, tagName, targetCommitish, assetCount: (.assets | length), assets: .assets[].name}'

echo ""
echo "=== Public repo ($PUBLIC_REPO) ==="
gh release view "$TAG" --repo "$PUBLIC_REPO" --json name,tagName,targetCommitish,assets --jq '. | {name, tagName, targetCommitish, assetCount: (.assets | length), assets: .assets[].name}'

echo ""
echo "=== Verifying checksums on public release ==="
# Download SHA256SUMS.txt from public release and verify
TMPDIR=$(mktemp -d)
cd "$TMPDIR"
gh release download "$TAG" --repo "$PUBLIC_REPO" -p "SHA256SUMS.txt" 2>/dev/null || echo "SHA256SUMS.txt not found on public release"

if [[ -f "SHA256SUMS.txt" ]]; then
    echo "Downloading all assets for verification..."
    gh release download "$TAG" --repo "$PUBLIC_REPO" 2>/dev/null || true
    
    echo "Verifying checksums..."
    shasum -a 256 -c SHA256SUMS.txt 2>&1 | grep -E "(OK|FAILED)" | head -30
fi

cd /
rm -rf "$TMPDIR"

echo ""
echo "=== Checking tag targets ==="
echo "Private repo tag target:"
git ls-remote --tags "https://github.com/$PRIVATE_REPO.git" | grep "$TAG"

echo ""
echo "Public repo tag target:"
git ls-remote --tags "https://github.com/$PUBLIC_REPO.git" | grep "$TAG"

echo ""
echo "=== Checking for private material in public repo ==="
# Quick check - clone public and look for excluded patterns
TMPDIR=$(mktemp -d)
cd "$TMPDIR"
git clone --depth 1 "https://github.com/$PUBLIC_REPO.git" public-check 2>/dev/null
cd public-check

echo "Checking for excluded patterns..."
for pattern in ".chroma-run" "research" "personal-looks" "premiere-archive" "handoff.md" "handoff-archive.md" "CHROMA_V" "_HANDOFF" "_TASKS" "_STATUS" "debug_" "test_" "fix_" ".pytest_cache" "zig-cache" "zig-local" "secure" "_quarantine"; do
    if find . -name "*$pattern*" -o -path "*/$pattern/*" 2>/dev/null | grep -v ".git" | head -1 | grep -q .; then
        echo "  WARNING: Found private pattern: $pattern"
        find . -name "*$pattern*" -o -path "*/$pattern/*" 2>/dev/null | grep -v ".git" | head -5
    else
        echo "  OK: $pattern not found"
    fi
done

cd /
rm -rf "$TMPDIR"

echo ""
echo "=== Verification complete ==="
