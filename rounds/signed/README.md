# Signed arithmetic, including both overflow directions

Pre-measurement. Test whether idiomatic code that widens small signed
quantities before computing deltas, weights, prices or coordinates
can omit most three-way overflow tests. Use full signed endpoints,
checked host arithmetic and the exact Sierra bounded-int definition.
A candidate may replace an add or subtraction only when every result
fits the original signed type. Preserve the direction and payload of
every still-possible failure. The general rule should handle positive
and negative operands together. No assumption that a later cancellation
makes an earlier overflow safe. Keep signed witnesses isolated from
unsigned and felt normalizations and respect target availability.

Compare dd1a93fa7 and the isolated branch with ABBA, A/A and independent
integer reference calculations, boundary and failure cases, application
loops, active core and contract screens. Check the emitted code and the
mathematical transformation separately. Retain any increased costs.

## Result and limits

50cf47d0d against dd1a93fa7. Apple M4 Max, Rust 1.97.1, macOS 15.3.1,
one Rayon thread, A/A and two identical ABBA captures. Signed test
inputs include all ten widening pairs, exact positive and negative
endpoints, mixed add and subtract, branches, constants and deliberately
overflowing operations followed by cancellation.

317 of the 318 tests cut steps, estimated gas and range checks. The
empty loop was unchanged. No counters increased. The loop over 96 sets
of opening, closing, incoming and outgoing quantities fell from 4,643
to 3,202 steps, 524,610 to 340,190 estimated gas, and 863 to 287
range checks. There was no additional change to the 146 existing
application tests or the 738 core tests (single ABBA). Coverage is
deliberately concentrated on signed arithmetic. It does not establish
a similar improvement for arbitrary programs.

Run `python3 rounds/signed/review.py`. The Lean proof covers exact signed
endpoints, the ordinary and two error outcomes, field representation
of addition and subtraction and uniqueness on the signed domain.
The companion [signedcheck](../signedcheck) reads the emitted instructions
and checks all i8 pairs independently. It also explains the interpreter's
limitations. Neither proof certifies every Rust graph rewrite.

To rebuild with fresh paths, run rounds/signed/fixtures.py and
rounds/language/examples.py (the latter with --application) twice
each with `--baseline commerce --candidate signed`, and
rounds/flow/core.py once. The control uses commerce on both arms.
Run rust_fmt, scoped Clippy and release tests on compiler and
lowering. 123 Rust tests passed including capability invalidation
and arithmetic at the host limits.
