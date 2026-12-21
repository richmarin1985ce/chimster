"""Provider-neutral prompt contracts; capability discovery is not an embedded LLM."""
from .asset_recipe import RECIPE_EXAMPLE

PROMPTS = {
    "asset-forge": {
        "prompt": "Create an original asset from my design brief. Inspect project status and capabilities first. Translate the design into an asset recipe using the supported primitives. Stage the recipe as a new JSON draft, then run mesh-create through production_start or production_preview. Inspect the preview summary and publish only with the configured host authorization. Use mesh-model for revisions and mesh-lod or mesh-preview for derived assets. For native static NIF staging, use mesh-native-nif only if available for this profile, optionally with reviewed settings JSON for material references, scale and box collision. Never label an intermediate OBJ as native NIF.",
        "operations": ["mesh-create","mesh-model","mesh-lod","mesh-preview","mesh-native-nif","texture-material","texture-synthesize"],
        "required_tools": ["project_status","project_preview_create","project_apply_create","production_preview","production_apply"],
        "recipe_example": RECIPE_EXAMPLE,
        "gaps": ["Independent free-text interpretation", "Complete native collision, animation, rigging, texture delivery and independent retail validation", "Image synthesis, arbitrary sculpting and vehicle rigging"]
    },
    "worldspace": {
        "prompt": "Plan connected regional worldspaces from the supplied elevation and route data. Inventory artifacts and use one shared coordinate/elevation reference; validate seam alignment, regional cell budgets and explicit checkpoint links. Use only registered native-build operations where supported. Report absent terrain, native LAND/WRLD and transition adapters instead of inventing outputs. Preserve FormIDs and masters. No retail streaming or physics claims without runtime tests.",
        "operations": ["native-build","navmesh","validate-world","validate-interior"],
        "required_tools": ["project_status","project_artifacts","production_preview","fnv_world_check"],
        "gaps": ["General headless DEM/LiDAR ingestion and native regional terrain pipeline via bridge", "Checkpoint and dungeon network authoring via bridge", "Retail physics and streaming validation"]
    },
    "quest-studio": {
        "prompt": "Convert the supplied original story brief to staged quest, dialogue and script drafts with stable IDs, prerequisites and failure paths. Run supported quest and script diagnostics; build only supported native records and verify links. Report uncompiled scripts, unsupported record fields and runtime checks explicitly. Do not fabricate successful builds.",
        "operations": ["native-build","validate-quest","validate-legacy-script","validate-papyrus"],
        "required_tools": ["project_status","project_preview_create","check_quest","check_legacy_script","production_preview"],
        "gaps": ["Complete native dialogue, scripting and condition compilation across profiles", "Retail quest playthrough"]
    },
    "release-validation": {
        "prompt": "Verify project checksums, inspect native records and run supported world and asset diagnostics. Record exact revisions and hashes, unresolved references, unsupported formats, and missing retail tests. Never change a game directory or load order. Publish only specifically authorized staged outputs.",
        "operations": ["validate-world","validate-quest","validate-interior"],
        "required_tools": ["project_verify","project_artifacts"],
        "gaps": ["Retail executable tests", "Windows UI acceptance", "Performance and vehicle physics certification"]
    }
}

def catalog(bridge):
    from .workflow_graph import CONTRACTS
    operations=set(getattr(bridge,"production_operations",()))
    tools=set(bridge.registry)
    return {"mode":"client-interpreted prompt contracts; optional local-model workflow proposal via CLI (not bundled inference)",
            "orchestration":{"plan_schema":1,"status":"workflow_status","stage":"workflow_preview","apply":"production_apply","local_cli":"workflow run --execute","local_planner":"workflow propose --model LOCAL_TAG","durable_receipts":True,
                             "adapters":{op:{"input_kinds":sorted(kinds) if kinds else None,
                                              "output_suffix_kinds":outputs,
                                              "available":op in operations}
                                         for op,(kinds,outputs) in CONTRACTS.items()},
                             "plan_contract":"Store a schema 1 JSON other artifact with inputs (artifact ID to current SHA-256) and steps (id, operation, input, output, optional depends_on, aux_id, master_ids, edits_json). Use workflow_status before preview; pin plan_sha256 and revision. Pass the exact proposal token to production_apply only when authorized."},
            "workflows":[{"id":key,**item,
                          "unavailable_operations":sorted(set(item["operations"])-operations),
                          "unavailable_tools":sorted(set(item["required_tools"])-tools)}
                         for key,item in PROMPTS.items()]}

