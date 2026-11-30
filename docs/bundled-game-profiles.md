# Bundled game profile plugins — phase 1

Chimster is a private Windows mod-production workstation. Endable Foundry is a separate engine project. Ship nine active game profiles offline; preserve the deferred Oblivion Remastered metadata without enabling native writes.

Phase 1: versioned JSON manifests, deterministic registry, alias and capability validation, existing native profile API facade, package data and regression tests. This moves header/identity metadata and compatibility gates out of game-name conditionals, but does not yet modularize the actual serializers, compilers, NIF adapters, archive writers or UI. Existing behavior is intentionally preserved; no new compatibility or retail verification claim.

Phase 2: extract typed adapter protocols for records, archives, NIF, script dialects, navigation, LOD and validation. Share implementations across format families; resolve by explicit supported operation, not game-name switches. Unknown/unverified operations remain gated. Preserve native data and transaction boundaries. No arbitrary external plugin execution or auto-downloading in this phase.

Phase 3: connect profile selection to desktop/project identity, migrate remaining hardcoded dispatchers, validate all nine profile bundles in Windows installer and portable preview, including missing/incompatible profile failures. Use synthetic/original fixtures; no retail game assets in repository or third-party renderer.

Revised order: reconcile outstanding PRs; finish records/serialization and native NIF; stabilize Windows package; Quest Studio; worldspace; navmesh/LOD; remaining content; playable mod vertical slices; internal production build. Preserve source and freeze general-purpose procedural asset/rendering expansion. No public release.

Phase 2 initial pass: manifest-selected TES3/TES4 subrecord layouts, compression and extended-size routing, and Papyrus ABI selection via allowlisted adapters. Synthetic tests added. No native writer or compiler-execution certification. Prior main and PR CI failures had no accessible job log/steps; merge remains gated on fresh successful checks.

Native project writer pass: shared project builder delegates records/quest generation through explicit profile-owned writer selection. Only the existing FNV FormID writer is enabled; no other title inherits its schemas. Project transactions, staged output and stable IDs remain in core. Reconcile PR #57's independent project-build hardening before merging this stacked change. No new writer support or retail verification claimed.

NIF adapter pass: existing PyFFI 4.0.0.2 and Nifly target selection, version expectations and FO3/FNV collision-material eligibility are supplied through bundled manifests and shared immutable adapter contracts. Existing C++ bridge and legacy serializers are retained. Classic Oblivion has no enabled writer in this particular backend; do not conflate with other existing NIF tools. No new retail compatibility. The existing archive codecs need routing only, not replacement.

Physical format ownership pass: NIF implementations, profile contracts, collision materials, static import, legacy and modern exporters, and FNV/Oblivion LOD NIF codecs now live in `chimster/native_plugins/nif/`. Legacy imports are aliases of the actual modules to preserve API identity and mocking. No existing implementation is removed; native C++ helper stays separately built pending explicit packaging audit. Panda3D, ModernGL, UI and generic mesh data remain shared. Deferred Starfield-specific code is unchanged. Require source and frozen Windows regression checks before integration.
