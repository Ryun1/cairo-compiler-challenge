# Demand-driven signed returns

Before measuring. Preserve types through selection, a retained call
and another helper boundary. Require the smallest common signed range
to cover every exit. Transport only typed concrete values and literals.
Keep field and unsigned facts disjoint. Use the existing nonrecursive,
size-policy and target gates. Reconstruct the wide return for other uses.
Check values and mutable outputs, unused evidence, panic envelopes,
constants, missing extrema, and mixed widths. Compare to 24b7d3c6c.
Include unsigned return controls, downstream code size, regression
tests and emitted evidence. Do not count speedups from helper inlining.

## Observed

Repeated ABBA on Apple M4 Max, release 0c9651fc5 against 24b7d3c6c.
258 of 294 tests improved steps, range checks and estimated gas.
198 used fewer holes. No counter rose. The 256-row accrual test fell
from 22,723 to 9,252 steps, 3,584 to 512 range checks, 2,851 to 193
holes and 2,842,640 to 986,540 estimated gas. In the earlier exposures
test, each nonempty input saved a fixed 16 steps, five checks and
1,950 gas. This is a one-time saving, independent of length.

The 11 unsigned controls, earlier signed, joins, wide and tail cases,
146 application and 738 active core controls retained every counter.
Twelve Starknet classes retained all ABIs and selectors. The i128
product-only class shrank from 454 to 293 CASM words, both methods
from 649 to 495. The i32 and i64 product-only classes shed 37 CASM
words but added one Sierra word. Their two-method versions shed 30 CASM
words and added seven Sierra words. The echo-only and unrestricted
classes had identical compiled hashes. No class was deployed.

Run python3 rounds/signedreturn/review.py for the full offline review.
The Lean result establishes signed recovery, hull coverage and
observation under typed input assumptions. Compiler implementation,
trace extraction and VM correctness are outside that theorem.
Formatting, scoped Clippy and all 133 release compiler and lowering
library tests passed. For new measurements use locked release
cairo-test in workspace/contextual and workspace/signedreturn. Supply
a new output path and --baseline contextual --candidate signedreturn
to each reviewed script, twice, adding --application for the language
suite. Use contextual twice for the control and rounds/flow/core.py
once for core. Link classes.rs in corresponding detached image trees
using rounds/flow/link.py with workspace/<name>-classes as output.
Run classes.py with a new output path.
