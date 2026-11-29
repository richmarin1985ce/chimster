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
