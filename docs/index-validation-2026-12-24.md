# Development validation — 2026-12-24

Baseline source: `e53c2187ac1076d6f67581d82fc53cf7554f0bef` on dev/worldspace-native-forge-pass. Tests used an isolated checkout and disposable indexes on the actual Windows workstation (64-bit Python); no game files, original plugins, load order or saves were changed.

- Actual Steam metadata discovered the non-default Fallout: New Vegas library and verified both the executable and master. The scoped signature fallback returned the same unique installation in 0.3 seconds.
- Baseline retail read-only header indexing of the 245,650,747-byte FalloutNV.esm indexed **465,016** native record headers in 42.11 seconds; the cached refresh hit the existing index in 1.36 seconds. A benign GMST record decoded into two subrecords. These are source-level tests, not the desktop application's UI.
- The corrected worker, with default three readers, indexed the same 465,016 headers in a disposable on-disk database in 34.88 seconds, returned a foreground benign GMST in 2.02 seconds, and shut down in 0.08 seconds. Cache was removed; master size and modification timestamp remained unchanged. Timings are observed, not guarantees or equivalent cold-cache comparisons.
- Metadata scheduling now uses bounded 4,096-record keyset pages instead of rerunning the winning-record rank query for every completed record, and commits completed metadata in batches. Header scans can be cooperatively cancelled before completing and persisting a refresh.
- New tests cover custom library metadata, missing master, manifest traversal rejection, cancellation, ordered paging, dependency overrides, 1/default parallel readers, failed metadata handling, and thread shutdown. Existing FNV incremental and order tests also pass (7 focused tests total).

Remaining issue #98 gates: desktop wiring and responsiveness across editor panels, downloadable Calipy model manager and weight-free packaging, full native edit/save/reopen workflow and validation outside the self-reader, and the exact development Windows package. No merge to main, package, or claim of game compatibility was made.
