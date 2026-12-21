# Describe a model in Asset Forge

Open **Assets → Asset Forge → Create from text**. The viewport remains visible while the left-hand tool panel scrolls. Choose a tool group from the dropdown to reveal its controls:
Create from text, Manual generators, Edit mesh, Materials & UV, Collision & rig, File & export.
Both scrollbars and Tab focus reveal controls; wheel over the viewport still orbits/zooms as before.

1. Choose the target game (the main game selector initializes it). For Fallout: New Vegas, check one native record intent or leave all unchecked for automatic inference.
2. Describe an original model, for example "heavy steel mining helmet", "rusted metal crate", "bronze dagger", "wooden chair", or "industrial generator".
3. Choose an archetype explicitly if automatic inference is ambiguous, or to supply a model type when your description is otherwise free-form. Set detail and press **Generate from description**.
4. Review the editable shaded preview and **Review record / attachment plan**. Save a .casset, or export a new OBJ, GLB or supported static NIF using File & export. NIF export requires the corresponding helper and validated material/collision choices.

New Vegas checkboxes correspond to the bundled FNV record schema: STAT, WEAP, ARMO, MISC, CONT, AMMO, ALCH, BOOK, KEYM and NPC_. They filter compatible archetypes and persist the selected record intent. They do not allocate a FormID, create an ESP, equip a character, or install anything into game Data. For other games the portable generator is available but explicit record-type checkboxes are not yet defined.

The offline engine supports 21 original archetypes with bounded style, material and detail parameters; it is deterministic and requires no AI download. Not all natural-language details have geometry equivalents. Helmet geometry is a solid exterior study; outfits and characters use original reusable rig studies (not prompt-fitted wearable geometry). Preview swatches are not native DDS textures.

## Connecting a local model

Install and run Ollama separately on Windows, then install a suitable local text model using Ollama's UI or CLI. In Create from text, scroll to **Detect local AI models**, select one of the returned tags, or type an installed tag manually. Use `ollama list` in a terminal to inspect the exact tags. Delete the tag to return to the offline interpreter. Run `ollama serve` only if Ollama isn't already serving.

Detection reads the local model list at 127.0.0.1:11434. Generation sends only the description and bounded output choices to the selected local model after you click Generate. Returned JSON is validated against permitted kind/style/material choices and the selected record type; never executed as code. The window remains responsive during local inference. No external AI service, API key, automatic model pull, or paid service is required. Local model installation and compatibility remain your responsibility.

## Export and project compatibility

The generated record proposal uses the selected game profile and available NIF adapter, with native attachment verification explicitly false. Rigid equipment needs a real game reference for placement, scale and skeleton orientation. Outfit/NPC studies can export portable GLB with skinning but not native skinned NIF. Use a separate staged mod directory, native record tools and a lawful local New Vegas runtime for verification. No automatic game-folder writes.

Prompt projects use .casset schema 4, composing existing collision, rig, vertex color and concept-image data with prompt plan and generated geometry digest. Schemas 1–3 from main still open normally. Save record proposal JSON separately; changed mesh geometry is flagged for review. Materials and textures, native record creation, and retail compatibility are separate acceptance gates.
