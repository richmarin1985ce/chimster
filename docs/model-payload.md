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

Remaining work: freeze and audit the native inference dependencies, integrate
assembly into the same Windows install wizard, resolve the default model
relative to the frozen executable (not one-file temporary extraction), ensure
adequate disk space and robust activation/rollback, then smoke-test real
inference offline. Do not mark the model bundled until the actual payload
and runtime are delivered and a clean Windows acceptance run succeeds.
