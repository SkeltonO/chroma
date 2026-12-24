# CHROMA Release Process

## Versioning

CHROMA follows [Semantic Versioning](https://semver.org/) (SemVer): `MAJOR.MINOR.PATCH`.

- **MAJOR** — Breaking changes to saved grades, parameter IDs, or rendering output
- **MINOR** — New features, new stocks, new controls (backward compatible)
- **PATCH** — Bug fixes, documentation, internal refactors (no user-facing change)

Current version: **1.1.0** (release candidate)

## Release Checklist

Before every release, the following must be complete:

### P0 — Mandatory gates
- [ ] Full test gate passes (`./build.sh` — 336+ tests, 0 failures)
- [ ] `python3 -m filmlab doctor` reports `verdict: consistent`
- [ ] All 208 DCTLs match the C++ core (0 additional, 0 changed)
- [ ] Default image quality validated across all 138 stocks
- [ ] Skin-tone validation across diverse complexions
- [ ] Legacy saved grades load unchanged (backward compatibility)
- [ ] Release notes written (this file + CHANGELOG.md entry)
- [ ] Migration notes written (breaking changes only)
- [ ] Checksums generated for all distribution artefacts

### P1 — Recommended
- [ ] Live Resolve host load/render test on macOS
- [ ] UHD/HD performance benchmark recorded
- [ ] Cross-host interchange verified (TIFF/LUT export)
- [ ] PowerGrades imported and tested in clean Resolve project

### P2 — Before public announcement
- [ ] macOS build ad-hoc signed
- [ ] Windows/Linux cross-built (Zig)
- [ ] GitHub release created with assets + checksums
- [ ] Announcement drafted

## Branching Strategy

| Branch | Purpose | Protection |
|--------|---------|------------|
| `main` | Latest stable release | Protected — PR required, CI must pass |
| `release/vX.Y.Z` | Release candidate staging | Protected — PR required |
| `feature/*` | Active development | Not protected — PR to main |
| `hotfix/*` | Urgent production fix | Protected — PR required |

## Pull Request Requirements

Every PR must include:

1. **Clear title** — Conventional Commits format (`feat:`, `fix:`, `docs:`, `refactor:`)
2. **Description** — What changed, why, and how it was tested
3. **Test results** — `./build.sh` output or specific test module results
4. **Visual evidence** — Before/after renders for image-quality changes
5. **Migration notes** — If saved grades or parameter IDs are affected
6. **Reviewer** — Assigned quality-control reviewer

## Distribution Artefacts

| Artefact | Location | Notes |
|----------|----------|-------|
| macOS universal ZIP | `build/releases/` | Ad-hoc signed |
| Windows x64 ZIP | `build/releases/` | Cross-built with Zig |
| Linux x86-64 ZIP | `build/releases/` | Cross-built with Zig |
| macOS `.pkg` installer | `build/releases/` | Unsigned graphical |
| Windows `Setup.zip` | `build/releases/` | Unsigned graphical |
| Linux `Setup.tar.gz` | `build/releases/` | Unsigned graphical |
| `SHA256SUMS.txt` | `build/releases/` | Verified before publication |
| `FilmLab-Guide.pdf` | `build/releases/` | User guide |

## Hotfix Process

1. Create `hotfix/vX.Y.Z+1` from `main`
2. Fix only the critical defect — no new features
3. Run full test gate
4. Bump PATCH version
5. Create PR, review, merge to `main`
6. Tag and release immediately

## Rollback

If a release introduces a critical defect:

1. Tag the previous stable release as the new `latest`
2. Publish a hotfix PATCH release
3. Document the defect and root cause in CHANGELOG.md
4. Do not delete the broken tag — mark it `broken` in GitHub

## Signing

- macOS builds: ad-hoc signed (Developer ID signing + notarization pending)
- Windows/Linux: cross-built, unsigned
- Checksums: SHA-256 for every artefact, published in `SHA256SUMS.txt`

## Support

- Bug reports: GitHub Issues with `bug` label
- Feature requests: GitHub Issues with `enhancement` label
- Security: See `SECURITY.md`
