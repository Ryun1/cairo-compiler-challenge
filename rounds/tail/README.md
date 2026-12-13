# Tail traversal on an unchanged backend

Before measuring, try a stack loop for compiler-generated, gas-metered
single-tail loops with no local slots. Keep the initial stack setup outside
the loop. Replace only an ordinary direct recursive call returning precisely
its own outputs in order. Require agreement of every argument at the back
edge, including gas and builtin pointers. Preserve all branching, panic
paths, state changes, gas withdrawals, and distinct live SSA values.
Only existing Sierra operations are eligible. Start with the previous
integrated compiler 3f17988a1. Verify the new control flow with the Sierra
registry, gas and AP solvers, strict CASM annotations, independent simulation
and a formal tail induction argument. Reject changes needing a new network
feature. Inspect short-trip and failure costs as well as steady-state savings
on everyday array, parsing, balance, search and reduction loops. Use a
separate experiment if the default compiler is unsuitable.

## Selection and results

Compiler cf0b47df8 exposes `RootDatabase::set_stack_loop_budget`.
The default of zero disables the pass. The budget is additional Sierra
statements per eligible generated loop. The transformation requires an
ordinary direct self call followed by a return of the same results,
metering at entry, disjoint transfers, an arithmetic reduction, no
locals, no interior jumps and no unknown AP changes in the body. A
rejected local CASM check keeps the original. Check the linked program
independently, since the local check substitutes dummy callees.

Two discarded approaches motivated the design. A prologue storing all
parameters into AP-relative locations broke a join in the checksum
example. Removing joins still crossed an unknown AP change in a library
test, and increased dispatcher gas 105,800 → 106,900. A narrower version
compiled and ran all suites but cost 24 steps in a short nested loop.
The selected design peels the first iteration unchanged, then reuses
the stack prepared for the recursive call. Every subsequent back edge
carries all arguments and re-enters the same gas guard.

On Apple M4 Max, 0 versus 256, one Rayon thread, both interleaved
comparisons matched. The 2,048-item two-slot traversal fell from 40,982
to 38,933 steps and 4,384,890 to 4,179,990 estimated gas. A 96-item
span sum fell from 1,860 to 1,764 steps. 21 of 71 ordinary and targeted
tests improved. The early-overflow test gained one hole. All 87 unmodified
Starknet tests retained every counter, including the gas assertion.
Of 738 active core tests only one changed, a nested range loop dropping
367 → 358 steps. Sierra grew 45,195 → 45,619 statements across the
71 tests, 349,944 → 349,991 in core and was flat in the Starknet suite.

Run `python3 rounds/tail/review.py` for the replay. Link with
`python3 rounds/flow/link.py workspace/tail workspace/tailrun/driver "$PWD/rounds/tail/execute.rs"`
then run check.py on fresh paths with --control, twice with neither
flag, and once with --library. [Independent translation checks](../tailproof)
cover five emitted loop images. Costs and gas thresholds can change.
Equivalence requires adequate gas and excludes observing the amount
of remaining gas. The independent proofs do not verify the Rust compiler.
