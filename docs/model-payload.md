# Calipy offline model media (packaging groundwork)

Target: Qwen/Qwen3-8B-GGUF, Qwen3-8B-Q4_K_M.gguf, Apache-2.0.
Publisher revision 6a569868d07d3bd59e8b97fb001bf8c0b254bb20.
Source pointer:
https://huggingface.co/Qwen/Qwen3-8B-GGUF/raw/6a569868d07d3bd59e8b97fb001bf8c0b254bb20/Qwen3-8B-Q4_K_M.gguf

Exact weight size: 5,027,783,488 bytes.
SHA-256: d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785

The existing app release ZIP intentionally caps uncompressed content at 2 GiB.
Instead of loosening it, this component prepares five 1-GiB-or-smaller
model parts, an integrity manifest and a copy of the supplied upstream
license/notice. It validates the aggregate against the publisher's pinned
weight digest; the manifest alone cannot substitute a different model.
It operates entirely on existing local files and never downloads weights.

Developer packaging, after obtaining the exact model and required notices:
    
    python -m chimster.model_payload pack Qwen3-8B-Q4_K_M.gguf LICENSE.txt model-media

Verified local assembly into a **new** directory:
    
    python -m chimster.model_payload assemble model-media models

No existing directory is overwritten. Partial or tampered output is removed.
The assembly does not launch the model, include the inference DLLs, or change
any app release ZIP limits. Model-media generation and assembly currently
have only synthetic fixture coverage, not an actual 5 GB run.

## Versioned Windows installation

Build an inference-enabled app archive on the Windows build machine with the
local-ai extra installed:

    python -m scripts.build_app_release --local-ai --model-media model-media

This requires actual prepared model media and tests inference using the frozen
executable. Without the media argument it validates only the import of the
bundled runtime, not model execution. Direct versioned install (after acquiring
both files/media) uses:

    chimster app-release install APP_ROOT ARCHIVE.zip --sha256 TRUSTED_ARCHIVE_HASH --activate --model-media model-media

Or add model media to an existing versioned installation:

    chimster app-release model-install APP_ROOT model-media
    chimster app-release model-verify APP_ROOT

The verified model is shared at APP_ROOT/models, outside immutable version
trees. A second install reuses existing weights only after checking the pinned
digest; corruption blocks activation of the proposed new app. The first
inference using the default weight checks the pinned digest before loading.
The user can explicitly select a different GGUF. Portable mode resolves models
relative to the executable, not its temporary extraction folder. Run
`chimster calipy-test` to require actual local inference; it never executes tasks.

Remaining work: acquire and review the actual upstream weights/licensing,
freeze and test inference dependencies on Windows, provide distribution media
and integrate this command into the final graphical Windows setup wizard.
The normal app ZIP limit remains unchanged; real model tests remain open. Do not mark the model bundled until the actual payload
and runtime are delivered and a clean Windows acceptance run succeeds.
