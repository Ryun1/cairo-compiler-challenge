# Recover repeated amounts across a whole balance expression

Before measuring. Use the identical inputs from balanceplan. Compare
with the uncompressed balanceplan and cross-check the common control
077c9d25b directly. Group occurrences by actual immutable variable
identity with deterministic order. Work backwards from the root,
pushing natural multiplicities through both operand edges, including
a shared producer used twice. A debit has a separate opening amount
which must never be grouped with a subtraction of the same variable.
The sum of the recovered weights must equal the region width including
that opening. Use a bounded plan with no recursive tree expansion.
Require the entire existing monotonicity, closure, handler and purity
certificate before the rewrite. Measure both sides of the multiplicity
cap and the cost cutoff, including all negative controls.

Include a charge for materializing each nonunit coefficient as well
as multiplying by it. Compare one grouped schedule with the original
field DAG and continuing with individual checked operations. Keep
typed subtotals preferentially. Check both total and partial costs
on early overflow. Target only existing, enabled Sierra operations.
Check proof of coefficient propagation, direct control-flow outputs,
counterexamples to overbroad equivalences, class compatibility and
host-expected runtime observations.

## Result

Repeated measurements on Apple M4 Max, macOS 15.3.1, Rust 1.97.1
with one Rayon thread. Apply coefficients.patch to 97b23ccf0 to
produce d1e8c021d. The first library gate identified a changed sum
snapshot. Inspection showed the eight doublings of (a+b) represented
exactly as 256a + 256b with the same split and exits. After refreshing
only that case, all 178 compiler and lowering release library tests
passed alongside rust_fmt and scoped Clippy.

### Dynamic public function calls

The independent runtime harness checks 2,685 calls including
1,279 expected failures on a shared interpreter. A/B/B/A outcomes
and repeated counters matched and the two comparisons agree at
the initial 077c9d25b compiler. Total assembled words across all
methods change from 8,868 through 5,046 to 3,806. These functions
have no gas parameter.

| Computation | Original steps | Terminal split | With coefficients |
|---|---:|---:|---:|
| 32 independent charges | 102 | 40 | 40 |
| 32 equal charges | 102 | 40 | 10 |
| 32 charges from three variables | 102 | 40 | 14 |
| 32 credits from three variables | 40 | 40 | 14 |
| 122 doublings | 130 | 130 | 9 |
| Immediate failure on repeated charge | 21 | 56 | 26 |
| Immediate failure on independent charges | 21 | 56 | 56 |

The final version saves steps on 779 successful calls and leaves
627 unchanged. Range checks fall on 515 and holes increase on 515
by up to four. Among failures 558 improve in steps, 287 regress by
up to 35 steps. Range checks rise by up to two on 212 failures,
and fall on 322. A final check can delay an error. This is not a
worst-path speedup guarantee.

### Cairo tests

The two repeated A/B/B/A runs and same-code control were stable.
Across 405 cases the combined improvement over 077c9d25b is 206
lower step counts, 39 higher, 245 lower estimated gas counts and
none higher. Range checks fell for 137 and rose on 38. Holes fell
on 46 and rose on 106. Relative to 97b23ccf0 alone, 182 improve
in steps, 14 regress by up to seven and 196 improve in gas without
increases. Two earlier addition cases improved in steps and gas.
The 41 region cuts, 133 charge cases, 1,551 mixed arithmetic cases,
146 language and application cases and 738 core tests were unchanged.

### Review

Run `python3 rounds/balanceform/review.py` and
`python3 rounds/balanceform/runtime.py`. Linear.lean checks
schedule preservation under reverse substitution, permutation and
grouping, bounds on intermediates, and separation of the opening
balance. The arithmetic proof assumes the source is a certified
closed region. The Rust recognizer and code emitter require their
own tests and bytecode review. For fresh captures follow the
balanceplan instructions, use balanceform on the right and also
compare the focused suite with balanceplan on the left.
