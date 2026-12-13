# Replace a one-value signed overflow check with endpoint exclusion

Before measurement. Baseline 27cd1388f after product cancellation.
If the exact integer sum or difference of the actual typed operands
exceeds the destination by just one point at one end, generate bounded
arithmetic and trim that point before upcasting. On the exceptional
edge reconstruct the exact wrapped extreme of the original signed
result. Preserve possible overflow, underflow, checked first failures,
successful outputs and source effects. A shared MIN argument among
products motivates the experiment, but the transformation must work
without assuming shared inputs. Use only existing Sierra operations and
gate them by backend policy.

Test positive and negative extrema, all signed widths, explicitly
observed wrapped results, failure-vs-success discrimination, reordering
and unchanged negative controls. Check actual executed steps, memory
holes and gas in addition to RC. Retain any size, witness or gas
regression. Test after ordinary cancellation to avoid obscuring a
stronger identity. Compare ordinary controls, emitted programs, the
Starknet deployment footprint, core and host compiler tests. Use Lean
to check arithmetic and rejection conditions independently.

## Measurements

44d78803a against 27cd1388f, Apple M4 Max on macOS 15.3.1, Rust
1.97.1 and one Rayon thread. Two release ABBA cycles agreed across
the 362-case main suite and every auxiliary suite. A/A was flat.
116 tests used fewer steps, range checks and estimated gas. None
of the observed counters regressed. Returning the wrapped value and
a boolean for each of 256 two-product results, with every eleventh
input overflowing, took 18,909 → 17,813 steps, 770 → 514 range
checks, 745 → 49 holes and 2,040,380 → 1,817,660 estimated gas.
This includes constructing and checking both arrays.

The first inlined 256-result oracle exceeded a runner offset limit
on the baseline compiler. Generating the same oracle in an
inline-never helper kept all 256 checks. Ordinary +1 and −1 on the
right were already trimmed. The new pass catches addition and
subtraction of a negative unit, and widened two-product sums. In
the older 535-case campaign, 528 cases cost less gas. The 146
ordinary and Starknet tests stayed flat. Two of 738 active core
tests improved. Modular inverse with negative values dropped from
305 to 277 range checks and 2,118 to 2,076 steps, and extended GCD
from 223 to 205 and 1,657 to 1,630 respectively. Three core print
tests remain ignored.

One ABBA class capture verified selectors, ABI and compatibility
for 20 contracts. The i128 two-product CASM fell 357 → 333 words,
the two negative-unit contracts 180 → 155. Every pre-existing +1
and two-outlier class receipt matched exactly.

## Assurance and replay

The arithmetic proof checks rectangular enclosure, endpoint removal
and exact status plus wrapped result for an arbitrary continuation.
It supplies counterexamples outside the one-point budget. Its premise
is genuine typed integer operands. Independent emitted-program checks
are in ../endpointcheck and ../endpointtranslation. Only the covered
instructions, paths and models have this evidence. The Rust implementation
and the entire compiler have no general correctness proof here.

Run `python3 rounds/endpoint/review.py` with Lean installed. Regenerate
as in ../linearmul using workspace/linearmul and workspace/endpoint.
Use fixtures.py on the main and same-compiler runs, additional controls
linearmul/fixtures.py and signedmul/fixtures.py, and footprint.py with
a fresh JSON path for classes. Format, scoped Clippy and 136 release
compiler and lowering tests passed. Earlier shape tests now distinguish
a retained trim from an eliminated check. Tests cover denying each new
target capability, then restoring the policy in one database.
