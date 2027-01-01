#!/bin/bash
# Sync chroma-dev (private) -> chroma (public)
# Run from /Users/osamazassir/PROJECTS/Plugins/filmlab

set -euo pipefail

PRIVATE_REPO="SkeltonO/chroma-dev"
PUBLIC_REPO="SkeltonO/chroma"
TEMP_DIR="/tmp/chroma-sync-$(date +%s)"

echo "=== Syncing Private -> Public ==="
echo "Private: $PRIVATE_REPO"
echo "Public: $PUBLIC_REPO"
echo "Temp dir: $TEMP_DIR"
echo ""

# Clone public repo
echo "Cloning public repo..."
git clone "https://github.com/$PUBLIC_REPO.git" "$TEMP_DIR"
cd "$TEMP_DIR"

# Add private as remote
git remote add private "https://github.com/$PRIVATE_REPO.git"
git fetch private

# Get the commit to sync (current HEAD of nvidia/v111-verification-closure)
SYNC_COMMIT="f28021b"
echo "Syncing from commit: $SYNC_COMMIT"

# Create a clean branch from public main
git checkout main
git branch -D sync-from-private 2>/dev/null || true
git checkout -b sync-from-private

# Merge private changes (this will need manual conflict resolution for excluded paths)
echo "Merging private/main... (may need manual resolution)"
git merge "private/main" --no-commit --no-ff || true

# Now we need to restore excluded files from public main
# Exclude patterns - restore these from public main
EXCLUDE_PATTERNS=(
    ".chroma-run/"
    "research/"
    "personal-looks/"
    "premiere-archive/"
    "build/"
    "*.log"
    "*.tmp"
    ".DS_Store"
    "CHROMA_V*.md"
    "*_HANDOFF.md"
    "*_TASKS.json"
    "*_STATUS.json"
    "handoff.md"
    "handoff-archive.md"
    "debug_*"
    "test_*"
    "fix_*"
    ".pytest_cache/"
    "zig-cache/"
    "zig-local/"
    "secure/"
    "_quarantine-*"
    "*.pyc"
    "__pycache__/"
)

echo "Restoring excluded paths from public main..."
for pattern in "${EXCLUDE_PATTERNS[@]}"; do
    # Use git checkout to restore specific paths from public main
    git checkout HEAD -- "$pattern" 2>/dev/null || true
done

# Also restore the release directory structure that should be public
# Keep: docs/, dctl/, powergrades/, factory/, presets/, ofx/, premiere/, filmlab/, tools/, tests/, validation/, packaging/, install.*, build.sh, etc.
# But exclude build/ artifacts

echo ""
echo "=== Manual steps needed ==="
echo "1. Review changes: git status"
echo "2. Commit the merge: git commit -m \"Sync from chroma-dev: CHROMA v1.1.1\""
echo "3. Push to public: git push origin sync-from-private"
echo "4. Create PR on public repo and merge"
echo ""
echo "Or force-push main (if you're sure):"
echo "  git push origin sync-from-private:main --force"
echo ""
echo "Temp directory: $TEMP_DIR"
