# CHROMA 1.1.0 · Local release candidate · 28 December 2026

Source `a98c43a` on the private QA7 branch. The public branch at `6a50976` lacks the private factory catalogue. Public and private main remain at `be1c909` and `bbecdc5`. The seven private main-only commits include six merges. The current private source already contains the LogC3 and extraction fixes. Preserve both historical FilmLab tags. Reserve `chroma-v1.1.0` for a separately approved release.

## Verified on this Mac

- 53 test modules passed in 219.5s (8 workers). Fifteen targeted installer and photo tests passed.
- Resolve Studio 21.1.0.14 loaded the installed universal bundle. The loader verified all nine effect descriptors. Binary SHA-256 `ec806e92c07cc573f5d2a4b179f176e0556c9689b3385a0108f76bb5bce8d4d9`. The installed and extracted binaries match. All 251 local and 251 system DCTLs match. Only version comments changed in the tracked DCTL files.
- Studio Natural matches the approved 0.72, 0.65 and 0.35 settings. The chart and 13 portrait comparisons matched, including Silver. YRGB, managed YRGB, ACEScc and ACEScct matched after reopening. Decoded 48-frame HD and UHD exports matched, taking 6.463 and 23.172 seconds during concurrent tests. UHD used an HD source. No speedup claim.
- All 1,146 DRX paths remained unchanged. The only change among 2,747 tracked evidence paths was the previously committed public timeline caution. The 36 placement checks are prior QA7 evidence, not new runs.
- All 118 photographic files retain the previous catalogue entries. The rebuilt private archive passed offline verification. RAW application and host discovery remain unverified.
- The macOS archive under `build/qa7/v110/local` contains 54 tools. SHA-256 `ce228d6ca24ac4dc201f01412193f61701b3e477ee625e1d4eec6b6f7e1a5820`. Reproduce with `python3 tools/package_qa7.py` using the prior private staging inventory. The 61 extracted entries match the archive. Windows and Linux binaries compiled under `build/v110/cross`. Neither was host-tested.

## Hold and rollback

Keep this candidate local. Production signing, notarisation, clean-machine installation, Intel execution, sustained playback, licensing and the remaining interactive and RAW checks in [QA7](QA7.md) remain open. No public tag or release was created.

Quit Resolve, move the new bundle outside the scan paths and restore `build/qa7/v110/original.bundle` as `/Library/OFX/Plugins/FilmLab.ofx.bundle`. Verify the previous binary starts with `c0e03a5d`. The previous DCTLs are under `dctl/` in `build/v110/qa7-before.tgz`. Restore matching flat files in the user LUT folder and corresponding ZZ_CHROMA_ copies in the system LUT folder. Preserve unrelated tools. Reopen a copy of a known project.
