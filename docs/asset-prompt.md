# Prompt Asset Forge

Open **Assets > Asset Forge**. Enter one original asset description, select the
target game and detail level, and choose **Generate from description**. Examples:
"ornate steel sword with a wrapped grip", "curved bronze dagger", "wooden
shield", "granite rock", "pine tree", "wooden barrel". The offline interpreter
recognizes ten categories and bounded style/material choices; unsupported or
ambiguous categories are rejected rather than silently producing unrelated
geometry. Other descriptive details may not be realized by these recipes.
Manual rock, foliage and building recipes and all editing/import/export
commands remain available.

For optional language-model interpretation, enter an already installed local
Ollama-compatible model tag. The explicit Generate action sends only the
description to the loopback service at port 11434. Its JSON output is constrained
to asset kind/style/material enums; no generated code is executed. The built-in
offline path requires no model server and is the default. A live local model
is not required by the installer.

Sword/dagger geometry uses a grip-centered neutral pivot and a +Z blade axis.
The ornate High/Ultra mesh contains a geometric fuller, bevel, crossguard,
wrapped grip, trim, and separate material groups. Shield geometry is a
rigid asset; static props use a world-static role. The attachment plan
records the exact target engine family and available native NIF backend.
It is not an actual validated native skeleton binding. Use a lawful
game-specific reference for attachment transforms, scale and equip records;
native export remains geometry-only. Skyrim SE/AE and related aliases
normalize to the corresponding existing exporter. Unsupported native exports
are declared rather than guessed.

Save an editable .casset project to retain prompt specification and a digest of
the generated geometry; schema 1 and 2 projects remain readable. Save the
attachment plan separately as JSON. If geometry changed after generation, the
plan reports stale geometry (undoing the change can restore its digest).
Generated material IDs are not textured/PBR-ready native materials.

All desktop editor pages and Chimster-authored secondary dialogs have
horizontal and vertical scrolling to keep actions reachable at lower
resolutions; keyboard focus reveals a focused action. Asset Forge groups
secondary actions under File, Model, Materials & UV, Collision and Other.
