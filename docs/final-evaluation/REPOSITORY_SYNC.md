# Repository handoff

| Repository | Feature branch | Default | Implementation |
|---|---|---|---|
| [Private](https://github.com/SkeltonO/chroma-dev) | feature/qa7-resolve-workflows | main | 35a72f1 retained without a tree change at 0a52f127975e5bbae56dad0483ba06638e5c8d71 |
| [Public](https://github.com/SkeltonO/chroma) | feature/qa7-resolve-lookups | main | d686e4dd48c8ca896ebd56d6c8e40cc7c1709961 |

Private main previously pointed to bbecdc5. The later QA branch already included the LogC3 and chart corrections. The reconciliation preserved both histories. The public commit descends from 6a50976 and was staged independently using production source, generated tools, approved factory definitions, public tests, guide and documentation. All tracked OFX source files were compared byte for byte. The public checkout passed 48 targeted tests. The private RAW archive, host evidence, test projects and working material were excluded.

The immutable review reference is `refs/tags/checkpoint/chroma-v1.1.0` in each repository. Resolve the private evidence commit with `git rev-parse checkpoint/chroma-v1.1.0^{commit}`. This is a checkpoint only. The private release workflow triggers on chroma-v* tags. No release automation or existing FilmLab tag should be repurposed for this unsigned candidate.
