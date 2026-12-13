# Cancellation across arithmetic regions

Before measurement. Compare against 0c9651fc5. A successful checked
addition or subtraction defines an exact equation on its success edge,
even when the original check was essential. Expand only those equations
back from subsequent checked operations, treating other SSA values as
opaque atoms. Cancel opposite occurrences of the very same definition.
When a single positive value of the same type remains, it is already
a certificate for the entire result. An empty sum proves zero. Keep
the earlier checks in place and retain the original failure order.
Do not assume distributivity through checked operations, trust a value
merely because it has the same range, or infer facts from one incoming
branch at a join. Bound search effort independently of graph size.

Check signed and unsigned full-width values, inverse operations across
several blocks, nontrivial grouped expressions, repeated terms, updates
to a log, checked first and middle operations, swapped operands,
branch disagreement, aliased products and almost-matching controls.
Test public interfaces and disabled targets. Reproduce the half-width
signed helper from signedparamscheck. Compare interpreter observations,
whole VM counters, and size or hole regressions. Do not infer prover
throughput. Look for regressions from keeping source values live longer.

## Staging

Reuse the sparse form pass from [relations](../relations/README.md)
with its checked coefficient limits and existing dominance test. Start
with signed successes. Keep unsigned behavior. Reject empty sums absent
a dominating typed witness. Then test reconstructing facts through
bounded operations and upcasts on intermediate products, where lowering
may have already removed the first arithmetic check. Keep these changes
separable so their marginal effects are visible.

## Signed extension

3bbc7bd24 against 0c9651fc5. On an Apple M4 Max, both full ABBA
sequences reproduced every counter. In 564 tests 449 gas estimates,
344 step counts, 264 range-check counts and 191 hole counts fell.
No increase in these measures occurred. Netting 256 rows in ledger_256
saved 256 checks, 11,815 → 10,791 steps and 1,306,770 → 1,186,450 gas,
including input construction and output assertions. Prior call-site
tests had 155 gas and 150 step improvements. Three prior join tests
also improved. No change to the other suites, 146 application cases
or 738 active core tests. The i128 product identity still retained the
redundant check, motivating the separate bounded-representation study.

Run python3 rounds/relation/review.py to verify source and sample
identity, the A/A control, all counter deltas and the Lean theorems.
Linear.success and Linear.preserve assume typed operands and a
dominating same-type witness. Assembly observations are separate.
The compiler passed formatting, scoped Clippy and 134 locked release
compiler and lowering tests. To regenerate, build locked release
cairo-test in workspace/signedreturn and workspace/relation. Pass
fresh output paths and --baseline signedreturn --candidate relation
to each script listed in review.py twice, with --application for the
language script. Use signedreturn for both arms of the control. Run
rounds/flow/core.py once with the original revisions.
