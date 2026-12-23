# Calipy — P0 local intelligence
Calipy is the default **original antique caliper** avatar (inspired by historical
measuring calipers; no proprietary mesh/texture included). The same task
assistant opens from the character, plain text box, Help menu, or toolbar.
Manual/wiki help remains available. The character can be dismissed/hidden.
    
## Current implementation
- An approved proposal can open an exact registered editor, or bring a
  description into Asset Forge without modifying the mesh or writing game
  files. Native conversion, record creation and export remain explicit
  operations. The user reviews game/category and clicks Generate.
- The local GGUF adapter is lazy, CPU-only and isolated from network services.
  Inference runs outside the Tk event loop. JSON model output is validated
  against a closed action catalog. Stale or replayed proposals cannot execute.
- A model selector accepts only an existing GGUF; the test button requests
  real local inference, not just file discovery. Offline commands remain
  available even when the optional inference package or weights are missing.
- Game and editor name, a bounded tool catalog, two recent turns and up to four
  explicitly remembered game preferences are sent to the local model. No
  files, installed game assets, secrets, or project contents are automatically
  inspected. Preferences can be cleared, persist in
  ~/.chimster/calipy-preferences.sqlite3 and are scoped by game; conversation
  history is session-only. This is retrieval of feedback, not model training.
- The default model location is the versioned installation root/models or
  models beside a portable executable; source launches use chimster/models.
  The default model is hash-verified before inference. A developer can install
  the optional local-ai extra and select a licensed GGUF already on disk.
  See [offline media and installer commands](model-payload.md). No automatic
  download happens. Actual default model delivery remains open.

## Distribution policy — downloadable models
Do not bundle model weights in future installers. Ship the compatible inference
runtime and deterministic offline commands. Preserve existing installed GGUFs.
Provide a model manager with a refreshable catalog, recommended lightweight
models, manual GGUF import, download progress/cancellation, disk-space checks,
SHA-256 verification, license and publisher links, and per-profile selection.
Use a cached catalog offline; never download without explicit user selection.
Rank compatible models by measured Chimster command accuracy, RAM and storage
cost, CPU latency, license suitability, and publisher provenance. Recency is
a secondary factor, not a substitute for benchmark results. Prefer a small
instruction-tuned GGUF (roughly 100–150 MB) where quality permits; retain
Qwen2.5-0.5B as an optional baseline. No fixed model is mandatory.
The catalog must be refreshable independently of application releases.
This is a release requirement, not a claim that the manager is implemented.

## Subsequent acceptance
1. Confirm UI at small Windows resolutions and high DPI, with no blocked
   Asset Forge controls; verify character/text/collapsed behavior.
2. Run real Qwen inference with a small mixed suite for every active game,
   record context and unsupported intents. Measure latency and malformed output.
3. Integrate the existing typed DAG/project authorization layer; implement
   project-scoped semantic retrieval, reusable skills and outcome recording.
4. Complete the native asset export/record/retail pipeline. Only promote
   the corresponding Big Board milestones after verification.
