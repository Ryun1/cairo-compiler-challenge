# Generated arithmetic differential

Before running, generate 128 deterministic batches of 64 ordinary functions.
Each uses its own typed expression graph and runtime parameters. Evaluate
a separate reference using Python integers with explicit bounds at every
operation. Return the intermediates selected for observation, or require
the first precise Cairo panic payload. Exercise unsigned checked arithmetic,
shared subexpressions, alternate branch operands, cancellation after
failure, bitwise results, field arithmetic and paired quotient/remainder
after widening. Compare f8bc09b8f and the combined pricing compiler
3f17988a1 using identical files, ABBA release execution and one Rayon
thread. Reject any wrong value, panic, unstable output or changed syscall.
Keep each batch and evidence of all adverse resource changes, including
holes. These cases are correctness probes. Do not extrapolate the distribution
of savings to applications. Retain a separate replayable control.

## Result on Apple M4 Max, Rust 1.97.1

All 8,192 tests passed on each of four runs per input. 3,329 required
specific panic payloads. On the integrated pricing compiler 5,395 cases
took fewer steps, 307 took more, and all 307 were expected panics in
addition graphs. The largest step increase was 40 → 48 for seed 44087,
case 16. 7,168 estimated gas reductions, no increases. 3,811 cases used
fewer range checks, and 1,024 fewer bitwise instances. Memory holes fell
in 2,903 and rose in 1,350, mostly on quotient/remainder pairs. These
synthetic probes include the test wrapper and assertion. They sample one
input per graph and make no claim of exhaustive coverage or performance
on production traffic.

Run `python3 rounds/differential/review.py` to validate the retained
receipts or `python3 rounds/differential/run.py NEW_DIRECTORY` with
the exact release worktrees in place for fresh comparisons. For the
first-seed A/A use `--candidate previous --count 1`. Each file retains
the generated source fingerprint, baseline, every counter delta and
four checksums. The standalone test runner enforces values and panic
payloads during collection. Replay of JSON alone checks consistency.
