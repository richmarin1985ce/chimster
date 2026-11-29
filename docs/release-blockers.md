# Release blockers — internal alpha

Evidence snapshot: main b7446abab1d52d02b2b1af07a748d42b9d0f44a4; PR #50 head 454b2207f2f379d943cbe992449b350012142234.
No public release authorized.

| Gate | Evidence | Remaining |
|---|---|---|
| Main regression | Connector returns no PR-triggered runs or combined statuses for main; push runs not visible | Obtain exact-main regression results; no merge until applicable checks pass |
| Quest Studio | PR #50: four successful workflows, three running at snapshot; 11 ahead / 13 behind main | Revalidate reconciled head; synthetic byte preservation tests; native retail roundtrip |
| Windows runtime | Earlier PR packaging success is not independent installation evidence | Clean Windows install, launch, upgrade, uninstall and helper checks |
| Native records / NIF | Synthetic and public-format fixture checks are not retail certification | Cross-profile native roundtrip and dependency/identity verification |
| Worldspace / materials / UI | Not certified by this pass | End-to-end native workspace, transaction, undo and rendering validation |

Implementation, synthetic tests, packaged runtime and retail verification are separate gates. No percentage assigned without audited inventory.
