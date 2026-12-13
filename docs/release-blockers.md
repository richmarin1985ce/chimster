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

## Current evidence — 2026-11-30

Baseline `5eae28b89321b7fda93789c53d313249c3cbb1f0`. Earlier observations above are historical, not current blockers. Exact-head push runs: foundation 46539161355, modern NIF 46539161439, MCP 46539161424, preview 46539161577, installer 46539161385; all completed successfully. Preview job includes native helper build, unit tests, manual packaging and portable Windows desktop verification. Installer job completed build_app_release and artifact upload. Artifacts are unexpired at inspection:

- `chimster-preview-windows-x64` (78,671,017 bytes), archive SHA-256 `315eb0d88a3ffee300e9f25c5fc40f38204805a107f62873ba0433d0714b3538`.
- `installer-windows-x64` (74,444,718 bytes), archive SHA-256 `0d741e029b21ee4523011ae60c4c188e2e7aa6e05ba668b808a88b8813c4cff5`.

These are GitHub-reported artifact archive digests, not independently computed executable hashes. Physical installation, upgrade/uninstall, retail acceptance, and remaining native-format ownership audit are open. PRs 60–63 are frozen expansion work; do not merge them as part of alpha closure. No public packaged release authorized.

## December 12 — exact-main evidence

Main `f0515112a05009c31f4d2177d4e25666389849fc` (PR #80): exact-head push runs, all completed successfully: Foundation 47609098797, MCP 47609098801, Modern NIF 47609098825, Preview 47609098837, Installer 47609098833. Path-filtered or PR-only workflows are not counted as push passes. Current dependency pass adds common Windows runtime packaging and checks; do not infer success until both frozen workflows finish.


## Current evidence — 2026-12-13

Main `4587f7e469a1b1e3b3d5f83a4e6328face987e19`, PR #81 merged. Exact
SHA Actions push results (not PR-only results): Foundation [49014096890](https://github.com/richmarin1985ce/chimster/actions/runs/49014096890),
Panda [49014096965](https://github.com/richmarin1985ce/chimster/actions/runs/49014096965),
modern NIF [49014096943](https://github.com/richmarin1985ce/chimster/actions/runs/49014096943),
preview [49014096983](https://github.com/richmarin1985ce/chimster/actions/runs/49014096983),
installer [49014096941](https://github.com/richmarin1985ce/chimster/actions/runs/49014096941):
all success. Windows preview job verified the frozen dependency self-test,
offline manual and desktop smoke; installer job built the shared frozen
runtime and uploaded versioned output. Unexpired GitHub artifact archives:

- Preview ID 16633704174, 125,283,265 bytes, SHA-256
  `e9505e766b3bc8e0c4ed077c93619ec6d85603bc7da246d4a87d9272ddac003b`.
- Installer ID 16634210678, 119,522,889 bytes, SHA-256
  `9264a60761ee63112bebb1c51e12ea92496b4d7418daed4456a9437d1983b900`.

These are GitHub-reported archive digests, not independently downloaded
executable hashes. CI smoke selects tabs and checks imports, not every
editor operation. Physical installation, actual game acceptance, input
devices and GPU-specific behavior remain pending. No public binary release.

PR #82 prior head `b604d6e440e09d611190b0d58ace6e1b9fa26e07`: nine successful
exact-head runs (eight PR plus one push); three commits behind main. The
branch reconciliation must pass fresh CI. #74 remains 24 commits behind
and frozen as expansion work. #60, #61, #62 and #63 are drafts, 82 commits
behind, with existing work preserved. #61 and #63 preview failures occurred
in unit-test steps (46289923078, 46356604936); #62/#63 asset-quality push
failures returned no assigned jobs (46482030392, 46356599154). Do not treat
old successes as fresh or re-run these frozen branches unmodified.

Next focus: desktop activation and common project/workbench workflows,
then native rendering/material preview. Preserve native/headless gates and
cross-cutting revisions; see the current master checklist.
