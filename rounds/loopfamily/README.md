# Independent proofs for multiple loops in the same function

Before implementation. A function with a preprocessing loop followed
by a reduction currently loses all cursor and reduction reasoning
solely because more than one private unit exists. Share an entry
analysis among siblings. Track which exact variables start at zero
or at a zero-based core range separately for each direct loop. Reject
cross-calls, indirect or ambiguous entries, captured closures and
unsupported nested loops. Preserve the one-loop constraints on
back edges, conversions, panic order and all exit uses. Require actual
call identities, never source position or index names. No change to
public signatures, allowed libfuncs or gas accounting.

Exercise sequential counters and for loops, same and different
origins and types, first and second failures, mixed lengths and early
exit. Measure against rangecursor with release A/A and ABBA, independent
integer expectations and fresh compiler tests. Check the composition
argument in Lean. Include previous suites and ordinary Cairo. Count
both benefits and regressions.

## Evidence

The patch follows 7c6cc792a and produces 7f05bb25b. Formatting,
lowering Clippy, and 163 compiler and lowering release tests passed.
On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread,
the equal-arm control and both ABBA comparisons agreed within
each arm. Across 231 focused cases 188 use fewer steps, 13 use
up to 13 more, and 30 are unchanged. Gas fell on 188 and rose on
16 by up to 1,230. Range checks rose by one on three cases and
holes rose on 27 by up to 28. All measured counters were unchanged
on 1,601 cases in the eleven earlier suites and 738 corelib tests.

The most useful result for callers is the separate runtime-input
comparison in [familycheck](../familycheck/README.md). With 4,096
rows the two-pass bill drops from 233,509 to 159,804 VM steps.
For a 256-row debit a source literal changes the result dramatically,
from 205,200 to 8,236 steps, compared with 11,184 to 9,648 for
runtime data. The profiler records repeated table construction in
the former baseline. Do not extrapolate this literal effect to
dynamic inputs.

Run `python3 rounds/loopfamily/review.py` to check the source
digests, pins, earlier counters, controls and Lean lemmas, then
`python3 rounds/familycheck/profile_calls.py` and
`python3 rounds/familycheck/runtime.py`. The lemmas cover the
abstract origin and cursor arguments. Extraction of those facts
from lowered Rust data structures remains trusted. To regenerate,
use the scripts listed in review.py and batchcheck/reductions.py
with output path followed by `--baseline rangecursor --candidate
loopfamily`. Add `--application` for language/examples.py. For
control use rangecursor on both arms.
