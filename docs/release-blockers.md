# Release blockers — internal alpha

Baseline: main feb182b83df17385544d7d65dc8cc64527429c4d. No public release authorized.

| Gate | Evidence | Remaining |
|---|---|---|
| Main regression | PR #50 merged; exact-main push checks are not visible through the PR-only run endpoint | Verify exact-main regression and complete PR #53 (main-triggered packaging/native checks) |
| Quest Studio | Seven successful workflows on merged PR #50 head 6ec120a5e2552e6b47135cf5764724e0e6022eb9 | Localized native text, remaining profiles, retail roundtrip |
| Windows runtime | Preview/installer workflows on PR #53 running at inspection; foundation, public fixtures, legacy NIF, OpenGL and modern NIF passed | Clean Windows installation, launch, upgrade, uninstall, native helper checks |
| Native records / NIF / navigation | Collision extraction now uses the same bundled-helper integrity gate as mesh export and import on this review branch; synthetic mock regression added | Compiled helper and retail format verification; cross-profile native data preservation |
| Worldspace / UI | Fix canceled/duplicate plugin additions discarding drafts, and clear stale native viewport callbacks and environment on portable-scene load | End-to-end desktop activation, native placement, undo and streaming verification |
| Rendering | Strict duplicate-key rejection and normal-map orientation flag validation in material manifests on this branch | Native shader mapping, GPU framebuffer and fallback parity |
| Asset Forge | PR #54 preserves vertex colors during edits; four workflows passed and three running at inspection | Verify full native export/import color preservation; current modern exchange v1 does not serialize RGBA |

Implementation, synthetic tests, packaged runtime and retail verification are separate gates. No percentage assigned without audited inventory. Work is isolated from PRs #53 and #54; do not merge before applicable tests pass.

## Follow-up evidence
- Main d7cab6340d1e936285473be78ac985bcca75a35a includes PR #53 and main push triggers. Exact-main runs/statuses remain unobservable through the connector.
- PR #55 head dc471f1ca89850fc54581efb828e46206b73134c: ten successful workflows, including LOD, Panda, preview and installer. PR #54 head ede3bdb233245c9d8768847ebc69c508119f67cd: seven successful workflows. Both six commits behind main and reported not mergeable; revalidate after reconciliation.
- Manual acceptance is deferred, not waived. Use disposable project copies and never modify original game files or saves. Record installer/portable SHA-256, exact build revision, OS/GPU, helper integrity and offline launch; test upgrade/uninstall and rollback. For each supported profile (Morrowind, Oblivion, Fallout 3, New Vegas, Skyrim LE, Skyrim SE/AE, Skyrim VR, Fallout 4, Fallout 4 VR), record game version, native plugin identity/master resolution, edit/undo/export/reopen, asset and collision preview, worldspace placement and quest/script operations where supported, and actual game loading of the test plugin. Mark unsupported operations explicitly; preserve logs and backup hashes. No retail certification until observed.
