# One membership lookup per continuing editor buffer

Before measurement. The managed base made full recompile cycles
faster but bulk structural replacement more expensive. Iterate the old
map once to place continuing handles at their new indices. Only removed
keys need an additional base membership lookup. A missing stable handle
or a change to non-disk order must still reset the base. Keep the
full ordered view, disk reads, exact text, every close and fallback.

Measure snapshot submission and warm compilation including diagnostics
and CASM on mixed updates. Check clean, erroneous and recovered states
with the previous harness and compare large reorder costs separately.
Report cold start and RSS. Use b31a8b36a for the isolated comparison
and retain 58f09a382 as the pre-base reference, with no new API.

## Result

Compare b31a8b36acd3c0cd1de67ebcfe252d066ef4727c to
f54a80749 on Apple M4 Max, macOS 15.3.1, Rust 1.97.1,
release with one Rayon worker. Each workload used an A/A control
followed by ten ABBA cycles. Timings below are medians over cycles
of the two arm observations per cycle, in milliseconds.

| Workload | Reference | Candidate | Faster cycles |
|---|---:|---:|---:|
| 2,015-file mixed snapshots, 58f09a382 | 0.537 | 0.399 | 10/10 |
| 2,015-file mixed snapshots, b31a8b36a | 0.703 | 0.401 | 10/10 |
| Membership changes, b31a8b36a | 0.720 | 0.417 | 10/10 |
| Steady membership, b31a8b36a | 0.096 | 0.106 | 1/10 |
| Warm 215-file edit through CASM, b31a8b36a | 92.66 | 90.61 | 4/10 |
| Cold 215-file compilation, b31a8b36a | 2,692.79 | 2,537.92 | 4/10 |

The change resolves the structural replacement slowdown. Steady
membership edits became about 10 microseconds more expensive in
this run despite using the same path. Mixed bulk peak RSS was
49.48 → 51.10 MB against the older reference and 52.31 → 50.10 MB
against the immediate parent. Editor RSS was 813.35 → 813.55 MB.
Other projects were compiling concurrently. There is no consistent
editor latency improvement over the managed-base version.

All 120 editor states in the paired runs matched fresh compilation.
The additional 120-state diagnostics stream matched the earlier
fresh and reused observations, including 78 invalid inputs and
recovery. Seventeen release filesystem tests, formatting, scoped
Clippy and the slot and index models in Lean passed.

## Replay

Run `python3 rounds/snapshotorder/client_order.py`. To regenerate,
retain both original linked clients from recompile, build the CLI
and dependencies at the snapshotorder pin in workspace/snapshotorder
and supply a new output directory. The driver uses the recompile
release dependencies again for diagnostics. The model assumes an
injective index and placement of each surviving handle. Concrete
index lookup and mutation are exercised by the Rust and editor tests.
