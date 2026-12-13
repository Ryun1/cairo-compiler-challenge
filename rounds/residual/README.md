# Synthesize arithmetic after common terms cancel

Before measurement. Earlier rounds remove a check when a whole
input or an already available result equals the desired value.
Search instead for *two* existing typed values whose sum or
difference equals it, even when the source expressions need
full-width checked arithmetic.

For example a balance and its two snapshots may each be i128,
but the difference between (balance + dx) and (balance + dy)
is just dx - dy. If the updates are i64, their difference provably
fits. The original additions may still fail independently. The
optimizer must keep both first failures and all intervening
observations and may not use success on an unexecuted branch.
Include products, nested transactions, joins, reversals, reused
prefixes and unbounded negative controls. Keep the work budget
per function explicit. Require a dominating witness, an exact
coefficient equality, two actual typed operands, a target-legal
bounded operation, and exact interval evidence.

Compare ABBA counters and deployed sizes after the endpoint pass,
recording regressions. Exercise the existing checks, large
language and core suites, release builds and the arithmetic proof.
Do not assume all paths benefit, especially if a previously dead
temporary must now survive a call.

## Design and initial findings

Compiler 7972960fe after 44d78803a. The compiler first looks for
an available exact result. Failing that, it considers the last 16
narrow values, spending at most 2,048 pair comparisons in a body.
It uses a pair only if both are available, exact signed coefficient
vectors match after a cancellation and the complete interval of the
new add or subtract fits. The emitter independently reconstructs the
actual input bounds. A change of base or an ambiguous join must not
permit the substitution. The bounded search makes no assertion of
global minimality. A sum of two negative coefficients is beyond the
one-operation grammar in this round.

The first 618-case ABBA comparison reduced estimated gas in 409
cases, steps in 301 and range checks in 249 with no measured increase.
Keeping every old and new snapshot and spread over 256 rows took
21,326 → 20,302 steps, 1,282 → 1,026 range checks and
2,478,240 → 2,357,920 estimated gas. The independent application
classes preserve ABI and selectors. The i128 spread class changed
from 269 → 267 Sierra and 415 → 334 CASM words. The price-difference
class grew from 336 → 343 Sierra words, with CASM falling 534 → 452.
Class comparison is one release ABBA cycle on Apple M4 Max with
macOS 15.3.1, Rust 1.97.1 and one Rayon thread.

The Lean theorem uses a successful-prefix environment, equality of
the normalized forms, a typed certificate and availability of the two
new operands. An earlier failure retains its own trace. The theorem
does not establish Rust dominance analysis or instruction selection.
See ../residualcheck for a separate assembled-instruction investigation.

## Replay

Run `python3 rounds/residual/review.py` from the challenge checkout.
It checks both ABBA cycles, the A/A control and the single ABBA core
run. These agree with the initial 618-case result above. None of the
other twelve suites or 738 core tests changed counters. On the same
machine, 137 release Rust tests in cairo-lang-compiler and
cairo-lang-lowering passed. For a fresh application run, invoke
`python3 rounds/residual/fixtures.py OUT.json --baseline endpoint --candidate residual`
with the two pinned release worktrees in workspace. Use
`rounds/residual/footprint.py` for compiled classes. Receipts include
the host, source and toolchain fingerprints.
