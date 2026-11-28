# Quest Studio and DialogueViews

## Integrated production priority — 2026-11-28
Treat quests, dialogue and scripts as one shared authoring workflow. Starfield-specific work is deferred; preserve existing implementations. Active targets are Morrowind, classic Oblivion, Fallout 3/New Vegas, Skyrim LE/SE/AE/VR and Fallout 4/VR. Work may proceed independently while Windows packaging CI and retail acceptance are outstanding.

Ordered implementation gates:
1. Shared quest/topic/response/script identities and revision-aware editor selection; cross-navigation, stable source bindings and atomic undo/redo.
2. Native quest stages, objectives, journal entries, conditions, actor and location bindings; implement only verified layouts per game family.
3. Native dialogue trees, ordering, links, filters, responses, audio/localization bindings; preserve unknown fields and distinguish TES3 journal/topic data from QUST/DIAL/INFO and modern scenes/aliases.
4. Script editor linkage, game-specific symbols, lint, dependency graphs and diagnostics; native compiler/decompiler support with free licensed bundled implementations where feasible. External compiler bridges remain development references, not end-user requirements; do not claim native compilation without execution and fixtures.
5. Shared cross-editor validation, reachable-state preview, missing/deleted reference checks, script attachment provenance and staged plugin roundtrip; version history and rollback follow the project transaction layer.
6. Synthetic/public fixtures for each active format family, Windows packaged GUI verification and independent retail tests. A synthetic pass is not game certification.


PR19 passed all seven workflows and merged. New features:
- Native FNV QUST flags (start enabled, repeat topics/stages), delay, global/stage conditions, linked quest script and next quest references. DIAL category and rumor flag. INFO multi-line response numbering, per-line emotion, sound and animation bindings, prompt overrides, next speaker, speech challenge, linked topics and behavior flags.
- Native GECK draft export with embedded source in stage/INFO begin/end result slots. Requires explicit --script-draft when actions are present. No fabricated bytecode. Compile a separate same-name copy in GECK, then use quest-attach-scripts to accept only script collections with identical source, master order, record identities, flags, non-script fields and valid compiled size/reference counts. Never deploy the uncompiled draft. Does not validate opcode semantics or execute the GECK. GECK may change unrelated fields or empty script collections; importer deliberately rejects such donors. Compile individual scripts, not the dangerous Recompile All Scripts operation.
- Creation Kit DialogueViews XML (observed Diagram Version=12) inspection, explicit full FormID mapping, mapped filename, preservation of diagram-internal node IDs, unknown elements/resources and links, and optional node repositioning with link endpoint displacement. Desktop viewer/editor and CLI. Scratch generation of the observed XML subset is now implemented; compact ESL IDs and complete resource templates remain unsupported. Use an existing compatible locally supplied template with matching topology; actual CK load/save verification pending. XML is editor metadata, not the game's runtime dialogue. Native DLBR/DLVW records remain separate work. XML source observed in https://github.com/AndersonPaschoalon/Skyrim-DSilHand/blob/master/Data/DialogueViews/0200AE2C.xml (MIT repo; not copied into project). Regression fixture is original and synthetic. 
- Portable actor/reference/location alias bindings and cinematic scene phase/action timelines; actor overlap, target and time validation. Native Skyrim/FO4 SCEN/QUST alias serialization not yet implemented. New Vegas uses a different native conversation system.
## Commands
    python -m chimster quest-native native.json draft/Quest.esp --script-draft
    python -m chimster quest-attach-scripts draft/Quest.esp compiled/Quest.esp output/Quest.esp
    python -m chimster dialogue-view-inspect Data/DialogueViews/02000800.xml
    python -m chimster dialogue-view-remap Data/DialogueViews/02000800.xml staged/03000800.xml mapping.json --positions positions.json
    python -m chimster quest-scenes scene.json --scene Opening
Mapping JSON maps every view and branch/topic FormID as eight-digit hexadecimal strings, including unchanged IDs. Positions JSON maps diagram node IDs (not FormIDs) to [x,y]. Link geometry is approximated by interpolating endpoint displacement; branch bounds are not auto-resized. No automatic load order guessing. 
References: https://tes5edit.github.io/fopdoc/FalloutNV/Records/QUST.html ; https://tes5edit.github.io/fopdoc/FalloutNV/Records/INFO.html ; https://tes5edit.github.io/fopdoc/FalloutNV/Records/Subrecords/SCHR.html ; https://geckwiki.com/index.php/Recompile_All_Scripts .
Remaining section 14: actual native compiler/runtime verification, complete CK XML resource templates, native Skyrim/FO4 aliases/scenes/DLBR/DLVW and adapters for other game families. All newly implemented features await CI and retail testing.

Python API: generate_graph(output, graph, identities) accepts nodes with id/caption/kind and edges with source/target, plus an exact mapping of node keys to native FormID strings. This is an adapter contract, not yet wired to the desktop quest editor. CI execution deferred.

Generate an experimental layout with `python -m chimster dialogue-view-generate graph.json identities.json staged/02000800.xml`. Optional node `branch` identifies a branch node by graph key; containers are sized around explicit member bounds. This does not establish native ownership. Output must not exist. CLI regression execution deferred.

## Native Quest Studio index
New desktop tab opens an explicitly selected plugin, indexes native quest/topic/response/script records and navigates known relationships using stable plugin-origin/local identities or TES3 topic-qualified INFO IDs. Embedded source can be handed to the existing script editor as an unsaved copy (never writes the plugin). Skyrim-family VMAD base bindings are listed where the existing codec accepts them; Fallout 4 VMAD and unknown layouts remain opaque. Outside-index links are not treated as missing masters. VR typed offsets remain gated. Synthetic fixtures cover all nine active profiles; full native authoring, binding writeback, shared revision integration and retail tests remain outstanding.

Native Quest Studio now stages existing supported quest titles, stage logs, objective text, topic prompts and responses with profile-specific allowlists. Generated script-free FNV stage outcomes support normal/complete/fail. Localized plugins, deleted records, unknown text encodings and VR editing remain gated. Shared native transaction history supports undo/redo, validates stable record identity and references, and exports a new same-name plugin to a separate directory without touching the original. No native version-stamp edits, full stage creation, compiler integration or retail compatibility claim yet.

Generated script-free New Vegas quests now support insertion of new numbered stages and objectives in native order and editing existing supported stage-done, faction, actor and reputation comparison conditions. References are unchanged; stage-done targets must exist on the indexed target quest. New sections are a single undoable native transaction. Unknown layouts, localized records, unsupported condition functions and unverified profiles remain gated. Objective target creation, new condition insertion and native version-control stamp writing are still pending.

New Vegas generated layouts now support adding conditions to quest, stage or response scopes, adding objective targets and linking existing dialogue choices, with explicit native identities, live local target type validation and transactional undo. External master targets are not accepted without future independent resolution. UI accepts structured JSON for these advanced bindings. Native creation of new DIAL/INFO records, compiled script writeback and retail validation remain pending.

Native FNV dialogue creation now reserves new FormIDs using the shared allocator, inserts a DIAL and owned INFO group or appends an INFO to an existing verified response chain, updates HEDR record/group count and preserves existing record identities. New topic/response authoring is transactional, with undo/redo and staged export. Existing compiled/unknown layouts are gated.
