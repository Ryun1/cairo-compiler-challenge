# Incremental compilation after region optimizations

Before measurement. Profile the release client on the combined
58f09a382 compiler to locate the dominant repeated work when a
contract dependency, a contract body or only an unrelated overlay
changes. The earlier binding-index change did not improve end-to-end
latency. Keep all file contents, diagnostics, source locations,
selector and class metadata, order and emitted instructions.
Compare cold, genuinely edited, re-ordered, no-change and clean
states. Include implementations of dependency utilities reached
through imports, undo, errors, simultaneous edits and both direct
and managed inputs. Compare against clean compilation in separate
databases and retain memory and latency regressions. Avoid claims
based on a local query counter or lookup in isolation.

## Structural hypothesis

A 7 s process sample at 2 ms intervals included 1,765 / 2,630
main-thread samples under DiagnosticsReporter::check and 1,253
under a single deep_verify_edges subtree. Compare the 132-state
client once with and once without the unrelated file open/close
and reorder events, using the same seeds. Every actual class, ABI
and CASM matched. Submission plus compilation through CASM at the
first open had medians of 115 and 38 ms respectively over the ten
warm repetitions. Editing only the local expression took 43 and 41 ms.
This is exploratory with other activity on the host.

Split the stable managed snapshot away from the ordered view.
Retain every stable file handle across harmless order and extra
disk membership changes. A new overlay belongs to the lower
durability tier. The base index is valid only when all original
entries still have the same handles and all non-disk keys are
present in the same relative order. Reset or reconstruct the base
for unrecognized edits, closures, direct membership mutations or
bulk setters. Never suppress untracked disk validation. Measure
the whole client before accepting the memory tradeoff.

## Results

Candidate b31a8b36a versus 58f09a382, Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread, shared machine. All 480 editor states
in 20 A B B A cycles matched a fresh compilation on class, ABI and
CASM. Each cycle starts with a cold edit, then 23 warm actions.
Times below are medians across cycles of each arm's two per-process
medians. They include submitting the snapshot, diagnostics and compiling
through CASM, excluding the later JSON comparison.

| Client observation | Before | After | Cycles faster |
|---|---:|---:|---:|
| Warm, mixed session | 123.24 ms | 57.80 ms | 20/20 |
| Local edit and undo | 150.75 ms | 63.25 ms | 20/20 |
| Dependency change | 96.99 ms | 59.41 ms | 20/20 |
| Overlay membership or reorder | 127.79 ms | 53.95 ms | 20/20 |
| First compilation | 1,763 ms | 1,849 ms | 9/20 |
| Peak process RSS | 814.48 MB | 814.53 MB | 11/20 |
| Submit only, 2,015 or 2,016 buffers | 0.540 ms | 0.706 ms | 0/5 |

The local and dependency results reflect the surrounding session,
including accidental invalidation from prior membership changes.
They do not establish the same gains for a session that never changes
membership. The A-only warm medians were 145 and 123 ms. Timing noise
precludes small speed claims, particularly a cold-start claim. The
additional membership scan consistently increases isolated bulk cost.

The independent error and recovery driver compared 120 further states,
78 invalid, with clean and reused databases on both revisions. It checked
exact formatted diagnostics (after checkout-path normalization), insertion
order, fallback to actual disk contents after closing buffers, mixed
direct updates, imports, syntax errors and undo. The 17 release filesystem
tests, including 1,024 mixed actions, passed with scoped Clippy. Index.lean
proves the lookup and retention rules given a complete snapshot and
continuing handle identity. It does not verify Salsa, macro expansion or
the Rust implementation.

## Replay

Run `python3 rounds/recompile/client.py` and
`python3 rounds/recompile/diagnostics.py`. For new captures build both
release cairo-test images, keep their link dependencies, create
workspace/recompilerun and supply a new output directory to client.py.
For diagnostics use --capture in a separate checkout without an existing
diagnostics.json. Existing receipts are never overwritten.
