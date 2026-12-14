# Check single-item clipping by popping an immutable snapshot

Hypothesis before implementation. Relative to the selected sparse
projection compiler, replace the idiomatic `s.slice(1, s.len() - 1)`
and `s.slice(0, s.len() - 1)` by a single checked front or back pop.
With a preceding successful pop of the same snapshot and direction,
reuse the resulting remainder. This can remove the entire arithmetic
and range-check sequence. Keep the exact empty subtraction continuation,
including checked returns, error state and panic payload. Retain all
intervening work and use only the same array and exact typed operations.

Target only the canonical trim-min by one. The general u32 subtraction
hint compares against 2^32, and array_len has no corresponding emitted
bound check. Do not assume that a snapshot has at most 2^32 elements or
rewrite that general subtraction here. Check arbitrary positive
element sizes, front and back directions, hidden and empty spans,
multiple consecutive trims, a live alias, custom failure handling,
different sources and intervening observers. Measure routes, repeated
decoders, generated ABI calls, controls and class sizes before deciding
profitability. Check independent Lean and emitted-machine-code evidence
under explicit lengths and memory assumptions.

## Decision and measured effects

The two pinned tools are `6156236fce17573b19b92b2a6496ed9fb34ec122`
(A, projections) and `ad4be781ec66670633363bd35f61200a09a2041c`
(B, unitclip). The standard release pipeline selects these replacements
when the target supports the relevant existing Sierra operation.
Front and back capabilities can be removed independently. The pass
requires an exact typed decrement and conversion, lengths and output
from the same immutable snapshot, single-predecessor blocks, no shared
computed count and no intervening effects. Shared literals remain
available. The accepted representation is 1 through 64 cells wide.

The release pilot, AAAA and both ABBA repeats agree on 70 focused
tests. Steps fall in 56 tests, estimated gas in 59, range checks in 49
and holes in 47. No tracked resource increases. The five external
selectors and full contract ABI agree. The class uses 802 Sierra units
instead of 878, and 1,633 CASM words instead of 1,856.

| Metered application | Steps | Estimated gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| Scan 1,024 events, accumulate even and odd totals | 50,267 → 41,051 | 5,528,580 → 4,535,300 | 7,171 → 6,147 | 2 → 2 |
| Drop 896 oldest events | 37,752 → 31,480 | 3,999,610 → 3,309,690 | 3,207 → 2,311 | 3 → 3 |
| Drop 896 newest events | 37,752 → 31,480 | 3,999,610 → 3,309,690 | 3,207 → 2,311 | 3 → 3 |
| Clip 448 events on each side | 32,824 → 26,552 | 3,475,450 → 2,785,530 | 2,759 → 1,863 | 3 → 3 |
| Exhaust the span | 7,900 → 6,108 | 835,060 → 637,940 | 645 → 389 | 2 → 2 |
| Fail on final trim | 7,874 → 6,090 | 832,250 → 636,000 | 642 → 387 | 2 → 2 |
| Dispatch scan | 87,240 → 78,024 | 9,573,850 → 8,580,570 | 11,272 → 10,248 | 3 → 3 |
| Dispatch two-sided clip | 74,438 → 68,166 | 8,020,800 → 7,330,880 | 7,374 → 6,478 | 4 → 4 |

These tests include data setup, decoding and checked results. The
dispatcher exercises generated Serde and the library call syscall in
the local test environment. These are synthetic stream examples. No
network latency, elapsed CPU time or proving-time conclusions follow.
Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0
and Python 3.14.6, concurrent workloads.

## Assurance

The source guard checks whether the raw element count is zero.
The target checks whether the span contains zero **cells**. Those
tests coincide for a valid typed snapshot with positive element
width and a cell count below 2^128. The guard does not depend on
a 32-bit length bound. On success the original slice ends at either
the original end or exactly one width earlier. The failed slice's
range-check assertion cannot hold. The unit decrement's original
empty continuation remains reachable. If a preceding matching pop
already succeeded, even the second nonempty test disappears.
A preceding failed `.at(0)` still raises the bounds panic, while
an empty direct trim still raises the subtraction panic.

`Clip.lean` checks this rule, the mixed-direction and continuation
cases, and uniqueness of the field-division witness for every
supported width. The final counterexample explains why this rule
cannot simply be applied to a general subtraction hint. `Image.lean`
symbolically replays 35 concrete paths in seven readers under those
typed-input assumptions. It independently tracks affine lengths,
pointer kinds, checked branches, stack slots, call and return links,
panic allocations and payloads. The original invalid slice hints
produce infeasible checks. The candidate forwards the implicit
range-check pointer and uses no new range-check cells on those paths.

The harness reassembles every retained instruction and regenerates
the hint metadata. All 808 single-word and 16 single-hint mutations
are rejected. The larger subtraction and other-source controls
and their shared panic helpers have identical instruction words.
Denying both capabilities restores the predecessor's named output.
The Lean kernel checks 14 generic and 35 generated obligations. This
is a proof model for the rule and selected outputs. The Rust matcher,
complete VM, resource observations and changed out-of-gas thresholds
remain outside the equivalence claim.

## Reproduction

All 120 lowering tests, workspace formatting and lowering clippy passed.
No counters changed across 59 language examples, 87 Starknet tests and
738 enabled corelib tests under ABBA. Three pre-existing print tests
remain ignored. These controls show the limits of the measured gains.
No claim is made for workloads without a recognized trim.

The default receipt review is `python3 rounds/unitclip/check.py`.
With the pinned release trees, `--rebuild --focus` also regenerates
the captures and reruns each focused arm. Use fresh output paths
for regeneration.

```sh
# At each pinned checkout
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/unitclip/benchmark.py A rounds/unitclip/emitted-A.json
python3 rounds/unitclip/benchmark.py B rounds/unitclip/emitted-B.json
python3 rounds/unitclip/benchmark.py results rounds/unitclip/results.json
python3 rounds/language/examples.py rounds/unitclip/language.json --application \
  --baseline elisionrun/projections --candidate elisionrun/unitclip
python3 rounds/flow/core.py rounds/unitclip/core.json \
  --baseline elisionrun/projections --candidate elisionrun/unitclip
python3 rounds/unitclip/check.py --rebuild --focus
```
