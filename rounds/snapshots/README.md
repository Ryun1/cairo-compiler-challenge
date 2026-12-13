# Keep stable file handles through structural project changes

Pre-measurement hypothesis. When a client submits a complete snapshot
and any key moves or changes, the current implementation recreates every
file input, copies the entire previous public map, then clears every old
handle. Salsa retains the inputs for the database lifetime. An editor
opening one buffer in a large project should pay for one new handle.
Keep handles by exact key across insertion, closure, reordering and edits
in the same submission. Preserve the full ordered override view and disk
fallback, including files outside the snapshot. Never infer identity from
a timestamp, file length, content hash or iteration position.

Test structural change on the real Cairo core library and Starknet test
project, occasional generated overlays, order changes, mixed edits,
caller-visible membership and output checks against a fresh database.
Measure full validation and emitted artifacts in addition to the update
cost. Test a sustained larger project for retained memory and slot count,
keeping the managed state bounded. Keep ordinary edits, identical refresh,
new unsaved dependencies and source removal in the differential suite.

## Result

Keep the structural reconciliation in 43a8a5bdf against 07fe781fb.
Apple M4 Max, one Rayon thread, Rust 1.97.1, macOS 15.3.1. Each cycle
uses ABBA, taking the median per process after the first submission,
then the median of the two observations per arm, then the median of
cycle summaries. Other work was running. The A/A checks use the same
order on one compiler.

In four cycles of 480 updates of 2,015 or 2,016 buffers per process,
median update latency was 1.317 → 0.491 ms and peak RSS 76.45 → 45.06 MB.
This is the cost of submitting preconstructed snapshots with generated
padding. File enumeration and construction, validation of public maps
and compilation are outside this timed operation.

Eight further cycles each have 24 states of a 215-file project plus an
occasional overlay. Updating the snapshot fell from 0.337 to 0.246 ms.
Including diagnostics, class compilation and CASM generation the result
was 76.18 → 75.02 ms. The A/A control gave 80.52 and 78.77 ms. Overall
compilation improvement is inconclusive. Peak RSS was about 812 MB for
both. Dependency-edit medians fell from 75.82 to 53.25 ms across the
two phases, one of which also changes membership. This is specific to
the edit sequence. Class, ABI and CASM serialized after timing matched
fresh outputs for every state. The full ordered override map also matched.

Run `python3 rounds/snapshots/review.py`. Slots.lean models handle
separation, publication order and the visible snapshot assuming the
specified text writes and distinct incoming keys. It does not verify
Salsa or the Rust implementation. Release checks included 16 filesystem
tests, rust_fmt and scoped Clippy. To rebuild, link client.rs for each
tree via rounds/flow/link.py to workspace/snapshotrun/NAME, then run
`python3 rounds/snapshots/cycle.py NEW_DIRECTORY pipeline snapshots 8`
from the challenge root. Keep the same corelib and Starknet project
in both checkouts.
