# Project variable equivalence at actual uses

Before measurement. Against ac11533ff, measure whether retaining
only the information consumed by variable forwarding cuts peak
memory and compile time. A two-second sample of the 256-field
decoder showed 573 samples nested in EqualityAnalysis::analyze and
965 in lowered_body during the sampled part. This indicates a
candidate bottleneck, not a proportion of total build time.

Preserve the original public equality analysis, visit sequence,
placeholder identities, value equivalence, ownership safety, output
programs and behavior on unreachable blocks. The forwarding pass
queries only the immutable representative at a variable use in a
given block. Any newly introduced use after prefill must already be
a representative at that same location. Cross-check against complete
equality states at the query boundary and verify idempotence. Check
source and Sierra output, compiler tests and full release counters.
Keep compiler CPU, resident size and wall time separate.

## Result

c19a91e9a versus ac11533ff. Apple M4 Max, macOS 15.3.1, Rust
1.97.1, one Rayon thread, five ABBA cycles. Other work was active.
Medians over ten processes per arm, decimal units.

| Program | CPU seconds | Wall seconds | Peak RSS MB |
|---|---:|---:|---:|
| 16 fields | 0.617 → 0.614 | 0.639 → 0.626 | 282 → 279 |
| 64 fields | 0.634 → 0.617 | 0.641 → 0.623 | 419 → 354 |
| 256 fields | 2.108 → 1.889 | 2.122 → 1.898 | 1,883 → 1,289 |
| 256 arithmetic pairs | 1.216 → 1.140 | 1.227 → 1.150 | 1,074 → 854 |
| Language subset | 0.660 → 0.659 | 0.676 → 0.672 | 287 → 287 |
| Starknet project | 8.675 → 8.835 | 8.709 → 8.873 | 2,069 → 2,082 |

The final row compiles and runs 87 stock tests, including VM and
harness time. That boundary became slightly slower. The CLI programs
produced byte-identical Sierra, including against the earlier dominance
round. All 146 application cases, 564 signed arithmetic cases (two
ABBA cycles) and 738 active core tests (one cycle) retained the
same resource counters. Scoped Clippy, format and 106 lowering tests
passed. Test builds cross-check queries against complete equality states.
Lean proves preservation under idempotence and the use-closure condition.
It assumes deterministic transfer and does not prove the Rust implementation.

Run `python3 rounds/forwarding/review.py` with Lean installed.
For fresh macOS measurements use locked release builds of cairo-compile
and cairo-test in workspace/domtree and workspace/projection and run
measure_projection.run with a fresh Path and a dict mapping A and B
to the two absolute worktree paths. Reproduce the execution controls
as in rounds/dominance using `--baseline domtree --candidate projection`.
