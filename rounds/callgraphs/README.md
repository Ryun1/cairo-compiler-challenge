# Checked arithmetic across call and return boundaries

Before measuring. Compare spectrum c06331688 to signedreturn 0c9651fc5.
Recombine signed calls, private result layouts, checked products, state
observations, branch decisions, unrestricted alternatives and accumulation
on the integrated compiler. A separate Python evaluator determines each
expected result, including the first panic code, without wrapping. Exercise
the signed minima and maxima, zeroes, and independent non-boundary values.
Generate 2,048 groups of 64 Cairo tests (131,072 total), with eight
families in every group, plus an A/A control. Preserve the source
generator and ABBA receipts. Check ABI and emitted word counts in the
individual change rounds. Do not extrapolate generated test frequencies
to the usage distribution of applications. Analyze missed cases and
regressions separately. Include signed arithmetic without narrow evidence.

## Results

Completed all 131,072 generated cases with 1,692 exact expected
panics. Each result compares one-thread releases c06331688 to
0c9651fc5 on Apple M4 Max, macOS 15.3.1, Rust 1.97.1, in ABBA
order. A/A used the first 64 cases. Both executions per compiler
agreed on every resource vector. Steps, estimated gas and range
checks each decreased in 114,684 successful and four failing
cases. None increased. Memory holes fell in 99,561 calls and rose
by exactly one in 3,455 successful calls. An unrestricted full-width
arm kept its cost across all 16,384 inputs, including 1,688 panics.

For successful calls in the cross-function arithmetic family,
summing over 16,381 inputs gives 6,900,704 → 1,144,135 steps.
For the 16,384 state-observation cases it gives 1,580,215 →
981,408 steps. These generated functions intentionally repeat the
eligible shape. The frequency of gains and the sums describe those
inputs only. They do not estimate general compiler speed or fees.

Run `python3 rounds/callgraphs/replay.py` to regenerate every
source, reconstruct both cost vectors and verify checksums,
case names, first-seed control, compiler and machine bindings.
The archived record omits raw duplicate executions. Fresh execution
requires release cairo-test in workspace/spectrum and
workspace/signedreturn at the pinned revisions. Run stress.py
with control and a fresh directory, then experiment and another
fresh directory. The latter covers seeds 567341 through 569388.
