# Chimster — consolidated Big Board

**Reviewed 2026-12-19; evidence baseline main `8ed06636f0d204c14c997e4c540b5488e8450646`.** This is the controlling active-work dashboard. The [master checklist](master-checklist.md) retains detailed historical evidence and technical requirements; its dated priority/percentage statements are historical unless reaffirmed here. No code or features are removed by this consolidation.

## Assessment

Eight sectors, ten equally weighted milestones each. I = bounded implementation documented on main (1 point); P = partial, limited, or dependent implementation (0.5); O = open acceptance gate (0). Scores are a **provisional document/evidence-led milestone audit**, not source coverage, hours remaining, or retail readiness. No unmerged PR is credited as implemented. Main's four returned push workflows (Foundation, Modern NIF, Preview builds, Versioned installers) all succeeded at the exact baseline. This is not evidence of every workflow or every game being tested. No fresh local test run or physical Windows/retail test was conducted during this documentation audit. The older five-section 62% estimate is preserved but not directly comparable to this expanded denominator.

| Sector | I | P | O | Engineering milestone score |
|---|---:|---:|---:|---:|
| 1. Integration, regression & distribution | 5 | 3 | 2 | 65% |
| 2. Native records, compatibility & version control | 3 | 6 | 1 | 60% |
| 3. Worldspace, GIS, navigation & LOD | 3 | 5 | 2 | 55% |
| 4. Rendering, textures & visual compatibility | 3 | 5 | 2 | 55% |
| 5. Quest Studio, scripting & gameplay content | 4 | 4 | 2 | 60% |
| 6. Desktop workbench & diagnostic utilities | 3 | 5 | 2 | 55% |
| 7. AI interoperability & headless orchestration | 4 | 4 | 2 | 60% |
| 8. Asset Forge & native asset production | 4 | 4 | 2 | 60% |
| **Overall (80 milestones)** | **29** | **36** | **15** | **58.75% (~59%)** |

Progress toward 95% implementation gate remains distinct from retail/runtime acceptance. Retail acceptance is unverified, not a measured percentage. Advance scores only when documented milestone evidence changes; do not double-count shared prerequisites across sectors.

## Scope and release rules

- Windows x64 desktop only; Linux source CI is internal, no Mac/Linux distribution targets. Offline install includes required permitted dependencies; no required separately installed end-user modding utilities. Native game-specific file adapters stay in plugins; neutral core remains independent of external engines/services. Panda3D primary experimental renderer, ModernGL/CPU fallbacks retained.
- Equal active targets: Morrowind, classic Oblivion, Fallout 3, New Vegas, Skyrim LE, Skyrim SE/AE, Skyrim VR, Fallout 4, Fallout 4 VR. Distinguish native versions and VR behavior. Deferred: Arena, Daggerfall, Oblivion Remastered, Starfield, Fallout 76. No automated player-facing load-order management; retain read-only dependency context. Preserve legacy code.
- No required WorkKit or Endable dependencies, Perforce or paid services; no proprietary game assets in repository. Asset Forge and headless authoring are active; Flora Forge belongs within Asset Forge. Standalone campaign/content production (including Fallout 66/Flagstaff, old section 26) is paused; lawful original fixtures may test generic functionality. Use native local transactions, stable identities and verified opaque-field preservation across editors.

## Sector milestone ledger

### 1. Integration, regression & distribution — 65%

Historical section coverage: 1, 22, 25 (release/test infrastructure).

- [x] **I** — Local shared project store and immutable artifact revisions
- [x] **I** — Source/desktop entry points and current Windows online setup EXE
- [x] **I** — Foundation, native NIF, preview and installer CI on current audited main
- [x] **I** — Versioned app activation and rollback infrastructure
- [x] **I** — Explicit extension protocol and dependency manifests
- [ ] **P** — Fully offline self-contained Windows package, including native helper and GIS/audio dependencies
- [ ] **P** — Frozen preview/installer end-to-end functional smoke coverage
- [ ] **P** — Native mod archive packaging, dependency manifests and conditional install validation
- [ ] **O** — Physical clean Windows install, open/edit/export, uninstall and reinstall
- [ ] **O** — Final redistribution/license audit and signed release acceptance

### 2. Native records, compatibility & version control — 60%

Historical section coverage: 2, 3, 4 (internal only), 13.

- [x] **I** — Nine active profile identities and routing
- [x] **I** — Bounded structural parsing and lossless/no-op edit preservation
- [x] **I** — Staged native reference transactions and dependency checks
- [ ] **P** — Per-family typed field and record creation schemas, including VR/version variants
- [ ] **P** — Stable identity ledger, history and deletion coverage across all editors
- [ ] **P** — Master-set remap and typed reference traversal beyond bounded FNV layouts
- [ ] **P** — Semantic branch/merge, native VCS stamps, conflict and backup/recovery workflows
- [ ] **P** — Modern/legacy NIF format inspection, block editing and lossless roundtrip coverage
- [ ] **P** — Game-specific archive/string lookup, independent format comparison and cleaning/ESL gates
- [ ] **O** — Independent native format and retail roundtrip verification across all nine active profiles

### 3. Worldspace, GIS, navigation & LOD — 55%

Historical section coverage: 5, 6, 7 (world), 10 (spatial), 12.

- [x] **I** — Portable terrain import and editable sculpt/paint
- [x] **I** — Terrain-snapped placements, chunk storage and portable room/portal layout
- [x] **I** — Bounded structural world validation and export gates
- [ ] **P** — Native exterior/interior CELL/WRLD/LAND authoring and linked checkpoints
- [ ] **P** — Aligned regional GIS/geology/vegetation compiler (unmerged PR 74 not counted)
- [ ] **P** — Cross-cell landscape slot limits, seams, textures and native vegetation/LOD
- [ ] **P** — AutoNav collision extraction, multi-layer geometry, NAVI/NAVM and reciprocal door/seam finalization
- [ ] **P** — Native rooms, lighting/acoustics, triggers, occlusion, multibounds and older pathgrid adapters
- [ ] **O** — Continuous editable streamed world and production region rebuild
- [ ] **O** — Independent native traversal, transitions, LOD and navigation runtime validation

### 4. Rendering, textures & visual compatibility — 55%

Historical section coverage: 8, 11; visual parts of 10/12.

- [x] **I** — CPU and ModernGL preview paths
- [x] **I** — Instancing/BVH, picking and bounded LOD rendering foundation
- [x] **I** — Portable texture compression, material-map generation and preview
- [ ] **P** — Panda3D primary viewport and fallback parity
- [ ] **P** — Native DDS/texture slots and per-family shader/material mapping
- [ ] **P** — Water, weather, lighting, shadows and reflections
- [ ] **P** — Collision visualization, portal clipping and occlusion integration
- [ ] **P** — Texture-aware LOD, GPU streaming and performance budgets
- [ ] **O** — Physical GPU visual/performance benchmark on Windows
- [ ] **O** — Independent game-specific material/render parity fixtures

### 5. Quest Studio, scripting & gameplay content — 60%

Historical section coverage: 14–20 (content, audio, localization).

- [x] **I** — Portable quest graph and bounded state analysis
- [x] **I** — Bounded generated FNV QUST/DIAL/INFO authoring
- [x] **I** — GECK result-script source planning
- [x] **I** — Portable localization catalog, book/note preview and guarded FNV text writing
- [ ] **P** — Native quest actor/condition/reputation bindings and NPC/equipment/AI/package/economy records
- [ ] **P** — Script compile/attach/decompile and VMAD/native scripting adapters
- [ ] **P** — Scenes, aliases, dialogue views, quest-stage transitions and interface bindings
- [ ] **P** — Native voice/lip/audio/localization and illustrated text integration
- [ ] **O** — Independent runtime quest/dialogue/actor/voice playthrough
- [ ] **O** — Verified script compiler/runtime execution across applicable active families

### 6. Desktop workbench & diagnostic utilities — 55%

Historical section coverage: 21, 24, 27, 28, 30; desktop part of 1/22.

- [x] **I** — Menu-based 32-tool workbench and lazy editor mounting
- [x] **I** — Shared project dashboard, cross-editor navigation and offline wiki
- [x] **I** — Portable mini-game/text utility workflows and bounded UI smoke tests
- [ ] **P** — Dockable/customizable layouts, toolbar, global search, shortcuts and scroll-safe controls
- [ ] **P** — Font Forge, HUD/map markers, GFx and native interface validation
- [ ] **P** — Save Fixer: read-only native inspection and backed-up supported repair
- [ ] **P** — Crash diagnostics: native logs, record/asset correlation and confidence labels
- [ ] **P** — Isolated game-testing manager, screenshots, profiles and regression reports
- [ ] **O** — Physical small-window desktop workflow and crash/recovery acceptance
- [ ] **O** — Independent save repair and game-testing runtime acceptance

### 7. AI interoperability & headless orchestration — 60%

Historical section coverage: 23, 29.

- [x] **I** — Project-aware headless prompt/tool catalog with explicit gaps
- [x] **I** — Typed production DAG, dependency ordering and durable stage receipts
- [x] **I** — Pinned input/plan hashes, restart recovery and dry-run/approval infrastructure
- [x] **I** — Workflow gates and mock local-model proposal path
- [ ] **P** — Native export/edit transactions for all relevant job types and reversible approvals
- [ ] **P** — Live configured local model draft generation and offline inference packaging strategy
- [ ] **P** — Adaptive multi-stage replanning and repair under explicit approvals
- [ ] **P** — Visual node-based automation, filters, loops, reusable templates and independent client/session synchronization
- [ ] **O** — Live local model end-to-end job acceptance
- [ ] **O** — Frozen Windows headless project-to-native package integration test

### 8. Asset Forge & native asset production — 60%

Historical section coverage: 9, 31; asset parts of 10/11/12/17.

- [x] **I** — Editable original recipe/mesh authoring and deterministic triangulation
- [x] **I** — Portable material-map recipes and native static DDS swatches
- [x] **I** — Bounded PNG/JPEG concept reference project embedding
- [x] **I** — Portable skeletal preview and GLB with weights, hierarchy, binds and animation
- [ ] **P** — Native static NIF export/headless staging, material binding and collision across active profiles
- [ ] **P** — Production topology, UVs, texture baking, detail and orthographic reference-to-mesh workflows (description-driven archetypes and FNV record-intent selectors added; native fit/runtime gates remain)
- [ ] **P** — Interactive skeleton/rig/weight/IK, clothing fitting, weapons and reusable architecture/flora
- [ ] **P** — Native skinned NIF partitions, slots, skeleton mapping, morphs/FaceGen, native animation and batch optimization
- [ ] **O** — Independent retail equip, skin, animation and collision roundtrip acceptance
- [ ] **O** — Full native concept-to-asset integrated production acceptance

## Prioritized execution queue

| Priority | Task | Completion evidence |
|---|---|---|
| P0 | Verify independent native record fixtures and physical game/runtime integration | #88 reconciliation audited: five source blobs identical, five superseded by newer guarded implementations; all 26 regression cases present in main CI. Do not merge stale branch. |
| P0 | Complete native NIF integration acceptance and remaining prompt/editor #87 scroll scope | #82 static staging port merged via #97; compiled backend and Windows packaging checks passed on exact PR head. Retail collision/material, skinning and UI acceptance remain open. |
| P0 | Exercise Calipy's merged character/text-box, task handoff, and game-scoped preferences with the real local model | Source and packaged preview checks passed; real inference, semantic planning, learning and physical UI acceptance remain open. See [Calipy local intelligence](calipy-local-intelligence.md). |
| P0 | Build/verify a genuinely offline Windows x64 installer with packaged helper and default 8B GGUF model | Fresh Windows machine launches offline, reasons locally, opens project, edits and exports, uninstall/reinstall succeeds |
| P1 | Complete per-game native typed record schemas and version-control semantics | Lossless fixture matrix and guarded supported edits, not guessed native fields |
| P1 | Asset Forge concept-to-native asset vertical slice | Original concept → editable topology/UV/material → static weapon/rigged outfit NIF → native slot/animation preview → retail validation |
| P1 | Native world/interior/navmesh/LOD vertical slice | Linked interior/exterior checkpoint, terrain seams, doors, collision and validated traversal |
| P1 | Quest Studio integrated scenario | NPC, dialogue, conditions, compiled script and journal stages tested in supported runtime |
| P2 | Workbench and advanced diagnostic utilities | Physical desktop user-zero, save/crash read-only inspections, validated backups and testing manager |
| P2 | Headless production and visual automation | Repeatable approved jobs with live local inference, native outputs and rollback |
| P2 | Renderer/material fidelity and performance | Physical GPU benchmark, cross-family material fixture comparisons and native visual parity |

## Existing PR disposition (8 open at audit)

- [#88](https://github.com/richmarin1985ce/chimster/pull/88): superseded; five of ten source files are byte-identical with main, the other five replaced by newer guarded implementations. All 26 proposed regression cases are present in main (including the renamed typed integrity suite and expanded deleted-target guard). Do not blanket-merge.
- [#82](https://github.com/richmarin1985ce/chimster/pull/82): unique headless native static NIF implementation reconciled into [#97](https://github.com/richmarin1985ce/chimster/pull/97), merged after eight passing PR-head workflows. Preserve newer asset code; do not blanket-merge the old branch.
- [#87](https://github.com/richmarin1985ce/chimster/pull/87): prompt-driven Asset Forge and scroll fixes; reported nonmergeable; the Asset Forge-specific prompt code is reconciled against current rig/project schemas in this pass; broader desktop scroll changes remain separate. See [prompt workflow](asset-prompt.md). No retail claim.
- [#61](https://github.com/richmarin1985ce/chimster/pull/61), [#62](https://github.com/richmarin1985ce/chimster/pull/62), [#63](https://github.com/richmarin1985ce/chimster/pull/63): stacked draft reference reconstruction, UV/material, optional video reference; audit against current functionality and avoid required external dependencies; keep draft until tested. 
- [#74](https://github.com/richmarin1985ce/chimster/pull/74): isolate reusable GIS compiler from content-specific expansion, rebase and validate with lawful inputs.
- [#60](https://github.com/richmarin1985ce/chimster/pull/60): original modular showcase content draft; preserve, hold while campaign production paused; port only general reusable asset workflow if needed.

The original inventory itself closed or merged no PRs; see the dated verification ledger below for later merges. Follow AGENTS.md: exact-head tests before merge, verify merged revision, preserve native unknown data, document blockers rather than bypass checks.

## Verification ledger

- Exact audited main: [8ed06636](https://github.com/richmarin1985ce/chimster/commit/8ed06636f0d204c14c997e4c540b5488e8450646), merged original concept-to-rig study; four returned push workflows successful.
- Native integrity merge: [b7761990](https://github.com/richmarin1985ce/chimster/commit/b776199031317cbe3cd1c8fda6795294a48ba615); historical checklist reports 60 targeted source tests passed; Asset Forge study reports 18 passed.
- Root README explicitly describes the current executable as an unsigned online setup preview, without bundled Nifly helper. Native offline installation remains open even if CI was green.
- Historical 62% five-core-section score remains a comparison within that older rubric only. Full product acceptance remains unverified.

### December 19 — native property edits

Ported the typed property editor from #88 independently. Nine synthetic tests passed locally against the selected source dependencies. Coverage includes unchanged float bits during integer edits, ambiguous singleton rejection, Morrowind flags and repeated AI packages, and New Vegas container and weapon edits. Master indexing, session history, creation, remapping and UI reconciliation remain open. Scores unchanged pending wider coverage and independent runtime tests.

### December 19 — master bindings and creation

Reconciled session history, dependency ordering, override validation, native creation, inventory, remap and desktop changes from #88 with the newer parser and edit paths. Local subset passed 54 synthetic tests including 18 additional binding, master and creation cases. Check packaged UI behavior and independent game files separately. No change to the sector score.

### December 21 — Calipy P0 source pass

Default original antique caliper presentation, switchable text box, local GGUF selection and bounded task proposal/approval with Asset Forge draft handoff. Explicit game-scoped preferences persist locally. Bundled model and runtime, live inference, independent GUI/retail verification and project-scoped semantic orchestration remain open. No milestone score change pending acceptance. See [Calipy notes](calipy-local-intelligence.md).

### December 21 — Calipy merged and installation integration

PR #94 passed eight exact-head workflows and merged as `7cfc893e28089ef283e89eb4fdf4f322dda08229`; PR #95 passed seven workflows and merged as `a98b863b0ec1271045fc7f4ad7ff01c16899db74`. Main contains both. The model-install path shares verified weights outside versioned app archives; inference runtime inclusion is an explicit build option. Actual payload delivery and real Windows inference remain open; scores unchanged. See [offline media](model-payload.md).

### December 21 — verified continuation and remaining acceptance gates

- [x] #94 Calipy and #95 model media: prior exact PR heads green; their main push checks succeeded. Merged as `7cfc893e28089ef283e89eb4fdf4f322dda08229` and `a98b863b0ec1271045fc7f4ad7ff01c16899db74`.
- [x] #97 native static NIF port: five targeted source tests and all eight exact PR-head workflows passed; merged as `2559aa3cf4c4edd63036bd00e6e0596b29b1d377`. Legacy and compiled modern native backends verified in CI. Current main contains the same headless adapter blob.
- [x] #96 shared model installation: 22 targeted tests passed; Windows path-normalization regression repaired and all eight exact PR-head workflows passed at `71da6297e5972a469d4d498179232cb883bff089`, including the frozen Windows preview and versioned installer. Merged as `5911c8ffd560e52550e25d68279bbcb1ad163d28` and confirmed both new model-install and headless NIF sources exist on main.
- [ ] Post-merge push runs for #97 and #96 were still running at this documentation update; confirm exact revisions separately.
- [ ] Actual pinned Qwen2.5-0.5B-Instruct Q4_K_M model bytes (491,400,032 bytes), inference DLLs, redistribution notices and real frozen offline inference remain undelivered/unverified. Synthetic model-media fixtures are not evidence of live inference. The Windows packages passed with standard runtime dependencies, not the actual bundled model.
- [ ] Independent per-game static NIF/material/collision acceptance, native skinned models, animation and native project-to-package testing remain open.
- [ ] No score change: 58.75% provisional implementation milestone audit; no retail-readiness claim.
