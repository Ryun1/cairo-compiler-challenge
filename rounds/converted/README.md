# Converted debit regression

Before tracing the cause. The two mixed-width debit controls cost 800
more estimated gas in the combined release. Find the first change on
the previous to ledger lineage using the unchanged generated debit source.
Check both the source of the charge and runtime with original panic
payloads. Prefer a general representation or cost selection fix over
an exclusion specific to this example. Verify adjacent numeric cases and
ordinary workloads and preserve the failures we find.

First split. Selection 7778a7e5c and its independent u256 branch
retain the old counters. The bypass pass e30c07e3c exposes a high
limb through a join and additional materialization on the narrow path.
Investigate a general one-split debit plan when the opening value and
every unsigned debit are canonical widenings to u256. For a <= 2^128-1
and at most 256 charges of that size, a minus their sum is either
in [0,2^128) or negative and strictly greater than -2^136. Its field
representative fits a u128 exactly in the first case. Preserve the same
Option::expect call and original payload. Check short and full lengths,
early and late failures, self operands and unsupported operators.

## Result

b1b9f621e after bf7ad4e65 on Apple M4 Max, Rust 1.97.1, macOS
15.3.1, one Rayon thread. A/A first, then two identical ABBA captures
of 420 generated tests, 69 earlier debit cases and 146 language and
application tests. The 738 core tests ran in one ABBA. No changes in
the 884 application and core counters relative to the direct parent.

Of 420 tests, all 360 cases with at least three charges reduce estimated
gas. The 60 two-charge controls are flat. 254 cases save steps and 99
increase steps, all in early or extreme debit failures. Range checks
rise on 102 and holes rise on 32. The maximum adverse step movement is
62 → 97 for first underflow on 32 items. The optimized code computes a
full difference before testing and uses three range checks on failure.
A successful exact 32-item u128 case goes from 296 to 84 steps,
32 to one range check, 42 to 14 holes and 36,140 to 10,210 estimated gas.

In the earlier control suite only the two targeted cases changed.
Converted success fell 72 → 63 steps, six → four checks and 10,420 →
9,720 gas, with one extra hole. Failure fell 45 → 40 steps and
4,810 → 4,110 gas. This recovers 700 of the original 800 extra gas
on each case. The remaining 100 above the original fork is unresolved.

## Assurance and reproduction

`python3 rounds/converted/review.py` checks the captures and Lean
equivalence for any allowed sequence, including the case where the
sum of the charges does not fit a limb. It uses the existing splitter
specification with arbitrary hints. See [differencecheck](../differencecheck)
for independent checks of emitted words, hints and panic outcomes.
The proof does not cover the Rust matcher or gas exhaustion.

Rebuild with release binaries using fixtures.py, regions/debits/fixtures.py
and language/examples.py (with --application) and flow/core.py. Supply a
fresh output then `--baseline payments --candidate difference` for each,
payments against itself for the control, and selection against
elisionrun/balances for the earlier debit bisection. Run rust_fmt,
scoped Clippy and the 99 release lowering tests in the compiler tree.
