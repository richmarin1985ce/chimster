# Development infrastructure defaults

Creator-directed policy, applicable to Chimster and its showcase expansion development.

- Use free standard hosted runners for public, nonconfidential workloads when appropriate.
- Use isolated branches for dependency testing. Do not change main merely to test installation or runner availability.
- Keep private data and proprietary source code private. Do not copy them, credentials, private artwork or proprietary game assets to public branches, artifacts or logs.
- Use local execution or the authorized connector fallback where suitable. A connector commit is not evidence of execution; record exact tested revisions, commands and actual results.
- Preserve existing tests, review and release gates. Do not use paid runners or services without explicit authorization. Do not bypass CI merely because runner allocation failed.

Reference Forge and expansion authoring remain Chimster-only; original or authorized reference assets are processed locally by default.
