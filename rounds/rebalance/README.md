# Price alternative representations of a checked subtotal

Before measurement. Compare against e1f000cd8, keeping the original
ordering proof and fault tags. After proving that a whole segment
needs only its last check, combine literal contributions across
intervening terms and cancel repeated immutable operands. The
evaluation order of effectful code must stay unchanged. Plan the
subtotal with signed arbitrary-precision semantics, require a strict
reduction in the local bounded operation count, and retain the old
schedule on any overflow, missing operation, wider interval or
ambiguous identity. No reassociation outside a certified segment.

Compare existing mixed debits, accounting and dispatch, including
the 91 early failures that grew. Exercise narrow totals, mixed signs,
constant cancellation, order-sensitive exceptions, max-size windows,
casts, unchanged controls and effects. Validate prefix safety and
typed emission independently. Check CASM and Sierra size, costs and
extra materialization. Preserve every increase. Source, capabilities
and hidden compiler costs are distinct measurements.

## Observations

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1 and one Rayon thread,
compare e1f000cd8 to f5e8d02bf. A/A and two ABBA runs agree. Of
1,159 new cases, 1,062 use less estimated gas, 1,036 execute fewer
steps and 26 have fewer holes. None of these counters increased.
13 control suites and all 738 executed core tests matched exactly.

| Generated workload | Steps | Estimated gas |
|---|---|---|
| 256 metered items | 16,426 → 14,634 | 2,208,330 → 2,029,130 |
| 256 mixed bills | 7,979 → 7,211 | 833,710 → 756,910 |
| 256 via a local contract | 28,869 → 28,098 | 3,361,450 → 3,284,350 |

The range-check counts did not change. The local contract retains ABI,
selectors and syscall counts. CASM went from 640 to 634 words and
Sierra from 440 to 399. Its class hash changed.

Of 1,551 previous mixed cases, 774 now execute fewer steps than
e1f000cd8. Relative to the original compiler before both changes,
**49 early panic paths still execute extra steps**, down from 91.
The panic payloads matched. The bounded arithmetic price is a local
heuristic. There is no guarantee on the cost of each failing path.
See [independent instruction replay](../rebalancecheck) for the
separate translated corpus, including residual regressions.

## Reproduction

Run `python3 rounds/rebalance/review.py` for the captured receipts,
cross-revision checks and Lean proofs of normalization and check reuse.
The proof assumes correct extraction and typed materialization.
147 scoped compiler and lowering release tests passed.

Use the same locked CLI builds as [crest](../crest) with workspace/crest
and workspace/rebalance. For each generator listed in review.py use a
fresh output path and `--baseline crest --candidate rebalance` twice,
and both arms crest for the fixtures.py control. Add `--application`
for language/examples.py. Use flow/core.py for the core suite. Run
contract.py with a new output path for the local class and dispatch.
