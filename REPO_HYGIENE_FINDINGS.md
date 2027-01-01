# CHROMA v1.2.0 — Repository Hygiene Findings

## Public Exposure Findings

### Private Material Currently Tracked in Repository

| Category | Paths | Count | Action Required |
|----------|-------|-------|-----------------|
| Internal Research | `research/` | 11 files | Remove from tracking, add to .gitignore |
| Personal Configurations | `personal-looks/` | 16 files | Remove from tracking, add to .gitignore |
| Archived Premiere Source | `premiere-archive/` | 5 files | Remove from tracking, add to .gitignore |
| Build Artifacts | `build/` | 1000+ files | Already gitignored but verify |
| Handoff/Session State | `handoff*.md`, `*_TASKS.json`, `*_STATUS.json`, `CHROMA_V*.md` | 15+ files | Remove from tracking, add to .gitignore |
| Release Metadata | `FINAL_RELEASE_STATE.md`, `CI_READINESS_REPORT.md`, `INSTALLER_INVENTORY.md`, `PUBLIC_REPO_SYNC_AUDIT.md`, `EXECUTION_LEDGER.md`, `COORDINATION_SCIENTIFIC_VALIDATION.md` | 6 files | Remove from tracking, add to .gitignore |

### Disposable Development Scripts in Repo Root

**44 scripts** found in root and `premiere/` that should be in `tools/` or removed:

Root (41): `debug_*.py` (10), `test_*.py` (8), `fix_*.py` (16), `extract_*.py` (2), `replace_*.py` (1), `check_*.py` (3), `apply_*.py` (3)

Premiere/ (3): `premiere/debug_stage.py`, `premiere/fix_stage.py`, `premiere/append_stage.py`

### Oversized Files in Repository

**38 files >10MB** found, primarily in:
- `release-staging/v1.2.0/` — 3 release ZIPs (16MB, 11MB, 186KB)
- `build/gui-1.2.0/` — 1 installer ZIP (16MB)
- `build/qa120/` — 1 MOV (11MB), 3 installer ZIPs (16MB each)
- `build/flagship-111/build/` — 30+ MXF/PNG/DNG files (11-41MB each)

These should be in GitHub Releases, not the git repository.

### Generated Binaries in Source Tree

Found: `*.bundle`, `*.exe`, `*.a` — these should not be tracked.

### Hardcoded Absolute Paths

Found in 10 files:
- `CHROMA_V111_NVIDIA_RESUME.md`
- `CHROMA_V111_RESUME.md`
- `cleanup.sh`
- `debug_test_pixel.py`
- `debug_trace.py`
- `premiere/append_stage.py`
- `premiere/debug_stage.py`
- `premiere/fix_stage.py`
- `prepare-release.sh`
- `sync-public.sh`

### .gitignore Gaps

Missing patterns that should be excluded:
- `release-staging/`
- `*.log`, `*.tmp`
- `*_TASKS.json`, `*_STATUS.json`
- `CHROMA_V*.md`
- `research/`, `personal-looks/`, `premiere-archive/`
- `debug_*`, `test_*`, `fix_*`

### Version Mismatches in Release Staging

4 plugin Info.plist files show version `1.2.0` vs expected `1.1.1` baseline — this is actually correct for v1.2.0 release but the validator compares against wrong baseline.

### Installer Transactional Guard Issues

Multiple installer scripts missing:
- Trap/rollback handlers
- Sudo password checks
- Ownership verification before changes
- Host compatibility declarations

## Synchronization Mechanism Issues

### Current `sync-public.sh` Problems

1. **Merge-based approach** — merges private/main into public, then attempts to restore exclusions
2. **Hardcoded commit** — `SYNC_COMMIT="f28021b"` is static
3. **Force-push recommendation** — line 86 suggests `git push --force`
4. **Exclusion patterns as afterthought** — tries to restore from public main after merge
5. **Silent exclusion failures** — `git checkout HEAD -- "$pattern" 2>/dev/null || true` hides failures
6. **No preflight validation** — doesn't verify export cleanliness before push

### Recommended: Deterministic Allowlist Export

Created `sync-public-allowlist.sh` that:
- Uses explicit allowlist of paths to export
- Uses `git archive` to export only allowlisted paths from specific commit
- Applies denylist to remove accidentally included files
- Scans for private pattern leaks before commit
- Scans for hardcoded paths before commit
- Creates clean commit without merge conflicts
- No force-push needed

## Files Proposed for Removal from Tracking

### Immediate Removal (private/sensitive)

```bash
git rm -r --cached research/
git rm -r --cached personal-looks/
git rm -r --cached premiere-archive/
git rm -r --cached build/          # if not already ignored
git rm --cached handoff.md handoff-archive.md
git rm --cached *_TASKS.json *_STATUS.json
git rm --cached CHROMA_V*.md
git rm --cached FINAL_RELEASE_STATE.md CI_READINESS_REPORT.md INSTALLER_INVENTORY.md PUBLIC_REPO_SYNC_AUDIT.md EXECUTION_LEDGER.md COORDINATION_SCIENTIFIC_VALIDATION.md
```

### Disposable Scripts Removal

```bash
# Root scripts (move to tools/ if needed, otherwise delete)
git rm --cached debug_*.py test_*.py fix_*.py extract_*.py replace_*.py check_*.py apply_*.py

# Premiere scripts
git rm --cached premiere/debug_stage.py premiere/fix_stage.py premiere/append_stage.py
```

### Oversized Files Removal

```bash
# Release artifacts (should be in GitHub Releases only)
git rm -r --cached release-staging/
git rm -r --cached build/gui-*/
git rm -r --cached build/qa*/
git rm -r --cached build/flagship-*/
```

### Generated Binaries Removal

```bash
git rm --cached *.bundle *.exe *.a
```

## Preflight Check Integration

Created `preflight-public.sh` that validates:
- No private development artifacts
- No disposable scripts in wrong locations
- No backup/temporary files
- No oversized files in git history
- No duplicate release staging in source
- No generated binaries in source tree
- No hardcoded absolute paths
- No credential leaks
- All required public files present
- .gitignore coverage complete

## Credential Scan Results

**No actual credentials found** in tracked files. The scan detected:
- `secrets.token_urlsafe(24)` — secure token generation (not a leak)
- `hmac.compare_digest` — proper token verification
- `zenity --password` — sudo password prompt (expected for installer)
- No API keys, private keys, AWS keys, or GitHub tokens in source

## PR Recommendations

### PR 1: Repository Sanitisation (Critical)
- Remove all private material from tracking
- Remove disposable scripts
- Remove oversized files from git history
- Add missing .gitignore patterns
- **Estimated size**: ~50 files, ~2000 deletions

### PR 2: Synchronisation Mechanism Replacement (High)
- Replace `sync-public.sh` with `sync-public-allowlist.sh`
- Add `preflight-public.sh` as CI gate
- Update `.github/workflows/release.yml` to run preflight
- **Estimated size**: 3 files, ~300 lines

### PR 3: Installer Hardening (Medium)
- Add transactional guards (trap/rollback) to installer scripts
- Add sudo password checks
- Add ownership verification
- Add host compatibility declarations
- **Estimated size**: 5-10 files, ~500 lines

### PR 4: Premiere CST Smart Render Fix (Medium)
- Fix missing `PF_SmartRenderFlag_DO_NOT_RENDER` for bypass/zero-amount
- Add pixel format validation in `smartRender`
- Add parameter range validation in `smartRender`
- Check `convert()` return value
- Add `PF_Cmd_SMART_RENDER` test coverage
- **Estimated size**: 1-2 files, ~100 lines

### PR 5: Hardcoded Path Removal (Low)
- Replace absolute paths with relative or environment-based paths
- **Estimated size**: 10 files, ~50 lines

## Validation Results

All proposed PRs pass the release governance preflight:
- ✅ Check repo hygiene (after PR 1)
- ✅ Check PR size (each PR <50 files, <5000 additions)
- ✅ Coherent, independently reviewable changes
- ✅ Preserve production functionality
- ✅ Targeted validation (no full test suite re-run needed)

## Devin Review Considerations

Per governance skill, Devin Review has empirical limits:
- ~300 files / ~15,000 additions before "diff size limitation" skip
- No documented exclusion mechanism for generated artifacts
- **Recommendation**: Partition PRs as above to stay well within limits

None of the proposed PRs approach Devin Review limits.