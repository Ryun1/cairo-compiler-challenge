# Whole chunks in proven reductions

Before measurement. Evaluate amortizing cursor checks, stack materialization
and gas withdrawal on the proven field path of a widening span reduction.
Use only existing Sierra operations. Group 8 or 16 contiguous words under
one multi-pop. A failed multi-pop must leave the span and sum untouched,
then run the exact scalar remainder. The original first checked step,
bounds, cold path, terminal typed cast, panic payload and observer
restrictions remain. Keep metering on every cycle. Require explicit
opt-in and sufficient gas, an independent check of emitted semantics,
counterexamples, length and headroom boundaries, plus growth budgets.
Reject bad targets and preserve the existing validated candidate.

## Result and disposition

Retain 9811ed653 as an explicit experiment. The default configuration
uses neither the alternate loop metering nor this grouping policy.
Use set_reduction_width in cairo-lang-sierra-generator with the stack
loop budget set to 512 for this comparison. Both the baseline and
candidate use the same guarded reduction and stack loop policy.

Apple M4 Max, Rust 1.97.1, one Rayon thread, six interleaved runs in
order 1, 8, 16, 16, 8, 1 and a separate six-run scalar control.
On 2,000 fixtures covering ten width pairs, 8-wide saved steps, checks
and estimated gas on 1,160, increased those on 240 and left 600
unchanged. At 16-wide the counts were 940, 460 and 600. Both increased
short cases by at most 13 steps. The measured app suite contains 108
examples and 87 unmodified Starknet tests. Four examples got faster
and two slower, with no change in Starknet or 738 core tests.

| Iterated span length | Scalar steps | 8 wide | 16 wide |
|---|---:|---:|---:|
| 8 | 173 | 186 | 186 |
| 32 | 509 | 321 | 375 |
| 96 | 1,405 | 681 | 683 |

At 96 entries the checks fell from 104 to 40 or 36, and estimated
gas from 147,680 to 70,800 or 70,720. Total Sierra for the 108
examples grew from 51,819 statements by 143 or 207. Length 97
can be cheaper than 96 because the initial scalar step leaves an
exact multiple of 16. The additional funding required up front and
the gas cliff at boundaries are covered in [chunkcheck](../chunkcheck).
Do not assume equivalence under an arbitrary gas budget.

The first implementation copied a second out-of-gas label and failed
assembly. Restricting the copy to the straight-line portion ending
at the first return fixed it. An initial expectation that all cold
cases were identical was also wrong. After consuming a singleton the
remaining length is zero and the range guard succeeds even at maximum
accumulator. The runner now includes and checks that case explicitly.

## Checks and reproduction

Run `python3 rounds/blocks/review.py`. It regenerates test inputs
and checks repeated observations, compiler pins, all relocated words
and hints against the earlier scalar images and 1,460 added words
against the Lean layout. The proof covers prefix arithmetic, disjoint
branch obligations for valid lengths and machine encodings of the
insertions. VM behavior, trusted source recognition and sufficient
funding have separate assumptions. See the independent concrete replay
and adversarial checks in chunkcheck. No full compiler proof is claimed.

For a rebuild use the release compiler at the pinned revision with
cairo-test and sierra-compile. Link execute.rs as workspace/blockrun/driver
using the same test-runner dependencies as [batching](../batching).
In a separate copy without generated JSON, run
`python3 rounds/blocks/trials.py control {0..9} app core`. From that
directory import images and call `images.collect_all(images.HERE/"images.json")`
to rebuild the three sets of images. The scoped release gate passed
186 tests, rust_fmt and Clippy.
