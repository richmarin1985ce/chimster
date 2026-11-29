# Release blockers — internal alpha

Evidence snapshot: main `feb182b83df17385544d7d65dc8cc64527429c4d`; merged PR #50 tested head `6ec120a5e2552e6b47135cf5764724e0e6022eb9`. No public release authorized.

| Gate | Evidence | Remaining |
|---|---|---|
| Main regression | No PR-triggered runs or combined statuses returned for exact main; push runs not visible through connector | Obtain exact-main regression evidence before further merges |
| Quest Studio | PR #50 merged after seven successful workflows; synthetic condition byte-preservation coverage in tests/test_skyrim_quest_context_edit.py | Independent native retail roundtrip; localized and VR writes remain gated |
| Windows preview | [Run 46207493781](https://github.com/richmarin1985ce/chimster/actions/runs/46207493781), job 141173431542: native helper build, unittest discovery, package build, manual check, PyInstaller, helper bundling, offline manual and portable desktop verification all passed | Exact-main repeat; independent clean-machine launch and helper execution |
| Windows installer | [Run 46207493809](https://github.com/richmarin1985ce/chimster/actions/runs/46207493809), job 141173431686: bundled helper, release build and artifact upload passed | Exact-main repeat; independent offline install, launch, upgrade, uninstall and helper checks |
| Native records / NIF | PR #50 foundation, public fixtures, legacy NIF, modern NIF and OpenGL workflows passed | Cross-profile native roundtrip and dependency/identity verification; retail certification |
| Worldspace / materials / UI | Not certified by this pass | End-to-end native workspace, transaction, undo and rendering validation |

Implementation, synthetic tests, packaged runtime and retail verification are separate gates. No percentage assigned without audited inventory. Historical branches dev/native-worldspace, dev/modern-nif-viewport, dev/record-editor-completion and dev/integration-quick-wins have zero commits ahead of this main snapshot; no reconciliation needed for those four branches.
