# Calipy offline model media (packaging groundwork)

Target: Qwen/Qwen2.5-0.5B-Instruct-GGUF, qwen2.5-0.5b-instruct-q4_k_m.gguf, Apache-2.0.
Publisher revision 872f8a96064a1242ac3a3359cad77c3042548405.
Source pointer:
https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/raw/872f8a96064a1242ac3a3359cad77c3042548405/qwen2.5-0.5b-instruct-q4_k_m.gguf

Exact weight size: 491,400,032 bytes.
SHA-256: 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db

The existing app release ZIP intentionally caps uncompressed content at 2 GiB.
This component prepares one 491,400,032-byte model part under the existing
1 GiB part ceiling, an integrity manifest and a copy of the supplied upstream
license/notice. It validates the aggregate against the publisher's pinned
weight digest; the manifest alone cannot substitute a different model.
It operates entirely on existing local files and never downloads weights.

Developer packaging, after obtaining the exact model and required notices:
    
    python -m chimster.model_payload pack qwen2.5-0.5b-instruct-q4_k_m.gguf LICENSE.txt model-media

Verified local assembly into a **new** directory:
    
    python -m chimster.model_payload assemble model-media models

No existing directory is overwritten. Partial or tampered output is removed.
The assembly does not launch the model, include the inference DLLs, or change
any app release ZIP limits. Model-media generation and assembly currently
have only synthetic fixture coverage, not an actual model run.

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
digest; corruption or a different model identity blocks activation of the
proposed new app. The old 8B target was never verified as shipped. If a developer
has staged it, retain it separately before installing the smaller default.
No automatic deletion or replacement occurs. The first
inference using the default weight checks the pinned digest before loading.
The user can explicitly select a different GGUF. Portable mode resolves models
relative to the executable, not its temporary extraction folder. Run
`chimster calipy-test` to require actual local inference; it never executes tasks.

Remaining work: acquire and review the actual upstream weights/licensing,
freeze and test inference dependencies on Windows, provide distribution media
and integrate this command into the final graphical Windows setup wizard.
The normal app ZIP limit remains unchanged; real model tests remain open. Do not mark the model bundled until the actual payload
and runtime are delivered and a clean Windows acceptance run succeeds.
