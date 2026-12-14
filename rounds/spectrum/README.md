# Interactions in typed arithmetic and loop transformations

Before sampling. Compare dd1a93fa7 and c06331688. Investigate the
incremental effects of signed range propagation and checked products,
early selection of scalar debits, loop counter bounds and private span
cursors. Include all previous signed families, converted debits,
index controls, ordinary Cairo, original Starknet tests and core.
Keep negative changes and use matched sources. Cross-check cumulative
outcomes against the earlier f8bc09b8f for representative programs.

Run 4,096 new groups of 64 generated tests with repeated edges,
integer extremes, merges, panic order and value assertions. Vary
eager and conditional arithmetic, projections, indexing, aliasing,
and multiple independent or connected arithmetic regions. Sample
with an A/A control and interleaved ABBA per seed using the same
source and unmodified off-the-shelf Cairo test assertions. Keep
exact source hashes and complete counters per program. Only count
completed groups. Treat passing examples as falsification tests,
and resource distributions as coverage of these generators.

## Fixed suites

Release tools on Apple M4 Max (macOS 15.3.1, Rust 1.97.1), one
Rayon thread. 590 scoped Rust tests passed alongside Clippy and
formatting. Each row below is two identical ABBA trials of dd1a93fa7
versus c06331688. No standalone timing or proving speedup is implied.

| Workload | Lower steps | Higher steps | Lower gas | Higher gas |
|---|---:|---:|---:|---:|
| 146 applications | 3 | 0 | 3 | 0 |
| 318 signed calculations | 317 | 0 | 317 | 0 |
| 185 joins | 179 | 0 | 179 | 0 |
| 287 products | 251 | 0 | 251 | 0 |
| 221 wide products | 220 | 0 | 220 | 0 |
| 420 debit conversions | 158 | 3 | 270 | 0 |
| 101 indexed loops | 77 | 4 | 77 | 4 |
| 46 related loops | 31 | 6 | 33 | 6 |

The 738 core tests had unchanged counters (one ABBA). The indexed
96-item sum fell from 2,527 to 1,769 steps, 288 to 99 range checks
and 272,760 to 183,730 gas. Both dot and receipt examples at 96
items fell from 3,585 to 2,540 steps, 383 to 98 range checks and
385,210 to 260,760 gas. Short paths are mixed. One early overflow
cost 300 more gas and one-element search used three more steps.
Filtering 96 items increased memory holes from one to 72. Three
short conversions cost four extra steps at most.

Repeating four suites against the earlier f8bc09b8f fork also
reproduced the common endpoints. Counting every case once across
59 ordinary language tests gives 82,832 → 66,843 steps, 1,919 →
1,290 holes, 11,201 → 7,948 range checks and 9,270,610 → 7,412,530
estimated gas. All 87 Starknet cases retained the gains measured
in commerce, including original assertions. Two empty language cases
still regressed. Overall 57 of 146 reduced steps and gas. All 101
indexed gas values fell and 100 reduced steps. Of 420 converted
cases 408 were below the earlier gas cost and 12 tied it, while
84 increased steps. The suites are coverage tests with repeated
shapes and multiple lengths, not estimates of workload frequencies.

Run `python3 rounds/spectrum/review.py`. Recapture each of its SUITES
using fresh output paths with `--baseline commerce --candidate spectrum`,
adding --application to language/examples.py. Repeat for the
earlier comparison with --baseline previous. Run flow/core.py with
the first comparison. Run stress.py control and stress.py experiment
with separate output directories. The larger experiment is tracked
and qualified separately with replay.py.

## Differential results

All 4,096 groups completed with the same compiler pair and machine
as the fixed suites. The 262,144 generated checks include 57,087
exact expected failures. Their assertions succeeded on every ABBA
arm. Replaying the archive independently of the live files reproduced
the same integer outcomes and counts.

| Cost | Lower | Higher | Largest increase |
|---|---:|---:|---:|
| Steps | 184,815 | 1,157 | 4 |
| Estimated gas | 188,601 | 0 | 0 |
| Range checks | 182,716 | 910 | 2 |
| Memory holes | 109,250 | 2,053 | 4 |

Counting each generated case once gives 47,640,804 → 27,123,480
steps and 5,772,026,650 → 2,967,930,320 estimated gas. Successful
weighted reductions contributed 14,585,122 → 6,249,304 steps.
The maximum step regression includes seed 483033 case 28, from
28 to 32 steps. Preserve these tradeoffs even when gas improves.
Use `python3 rounds/spectrum/replay.py` to recompute the table and
verify generator hashes, controls, pins and outcomes from receipts.jsonl.gz.
