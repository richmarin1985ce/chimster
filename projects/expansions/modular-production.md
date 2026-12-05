# Showcase modular production, first pass

Use the canonical architecture-kits.json in examples/expansions and preserve all quest, world and asset IDs. The first generator is part of Chimster and uses its architecture mesh builder, Asset Forge session and versioned asset save API.

From repository root:

    python -m chimster.showcase_kits examples/expansions/architecture-kits.json local-data/showcase-pass-01
    python -m chimster.showcase_kits examples/expansions/architecture-kits.json local-data/flagstaff-pass-01 --project flagstaff
    python -m unittest discover -s tests -p test_showcase_kits.py -v

Each kit has an editable assembly.casset, individual local-origin .casset modules, five-view SVG orthographic massing sheet and placement/material manifest. Open any .casset directly in the Chimster Asset Forge tab. All geometry is original, in provisional metres. No proprietary content, third-party modeling program, texture image or retail executable is required for this pass. The SVGs are measured concept blockouts, not finished illustrated concepts. Semantic materials are placeholders; native conversion, textures, collision, snapping, windows, stairs, varied roof profiles, UV scale and runtime verification remain pending. Do not treat the generic room shells as finished versions of their narrative zones.

Production rotation: Flagstaff, Baltimore, Nautica, Coldharbour, Hunting Grounds, The Pits. Each pass: reconcile current main and open PRs; inspect existing assets and designs; pick a distinct kit or playable slice; produce concept/orthographic source, editable meshes, materials and collisions through Chimster; add game-specific record/placement work; validate native formats and scripts; record exact tested commit and output hashes. If an in-scope Chimster capability blocks production, implement and test it in a separate reviewable change; otherwise ask the creator before adding resources or scope. Do not work around the tool with an external authoring program. Never redistribute base-game files. Retain existing engine testing and bug-fix work independently.

A common release target is a goal, not certification. Each expansion must pass its own native plugin, asset, script, navigation, save/load and retail runtime gates before a playable release.
