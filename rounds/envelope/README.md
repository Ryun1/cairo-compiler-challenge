# Collectively bounded signed updates

Before measuring. A full-width balance can receive both positive
and negative updates in one checked spine. Prove every prefix lies
between the opening balance and final expression. For example
crediting 128, adding a signed byte and crediting 128 again always
has that property. The first and last contributions cover the
largest possible correction in the middle. This is enough to keep
just the final check even though the updates are not monotone.

Test intervals over all prefixes and all suffixes with checked
arithmetic and independently validate the selected endpoints.
A repeated signed increment of unknown sign gives a second proof
when it is the same immutable SSA value throughout. Compress equal
terms using a typed multiplication by the number of occurrences.
Collapse a group of literals only after checking the source order.
Keep unrestricted pivots and every effect in original order.
Require unobserved wrapped outputs, no observed intermediate,
common handlers on each failure direction, a legal typed subtotal,
and a cheaper plan on the selected target. Reject any uncertain
case. Preserve the classification of overflow versus underflow.

Compare against af2058f56 via A/A and repeated ABBA runs with
an integer oracle, all four widening widths, both signs, both
operators, first and last failures, misleading endpoints, calls,
different SSA inputs, live prefixes and genuine repeated events.
Also measure deployed code, application and core controls and
the earlier monotone regions. Report early failures and artifacts
separately. Require Lean checks of both arguments and independent
inspection of the emitted operations.

## Measured on Apple M4 Max

macOS 15.3.1, Rust 1.97.1, release, one Rayon worker. Compare
af2058f56c179ff71c60c061ea736c0134499f9f with
b1225347895b106c6d332ff5c2106d363cddc665. A/A tied and both ABBA
cycles reproduced exactly. Of 1,066 targeted cases, 713 used less
estimated gas, 584 fewer steps, 504 fewer range checks and 241 fewer
holes. No counter increased. Twelve additional suites and the
738-test core check were unchanged, including the 87 Starknet tests.
Scoped Clippy and 143 compiler and lowering release tests passed.

| 256 shifts | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Payroll loop | 21,547 → 12,331 | 3,073 → 769 | 2,881,710 → 1,798,830 |
| Local contract test | 33,505 → 24,253 | 4,899 → 2,586 | 3,951,050 → 2,863,940 |

The contract test includes setup, dispatcher serialization, storage,
the final query and assertions. Three library calls, three reads and
two writes remain. Sierra shrank from 526 to 446 words and CASM from
1,038 to 660. The ABI and selectors matched. This is a constructed
payroll example, with eight identical contributions per shift.
A sequence with arbitrary per-hour rates does not have that equality.

## Reproduction

Run `python3 rounds/envelope/review.py` for Lean and receipt checks.
See envelopecheck for independent symbolic instruction and failure
evidence on the candidate. The Lean proof covers integer envelopes,
reassociation and the check outcome. Rust selection, typed emission
and placement are separate obligations.

For new runs put the pinned release trees in workspace/certified
and workspace/envelope. Run fixtures.py with a fresh output path,
`--baseline certified --candidate envelope`, substituting certified
for the second argument for A/A. Repeat for review.py's SUITES, adding
`--application` for language/examples.py. Run flow/core.py with the
same two compiler arguments. contract.py accepts a fresh output and
links both drivers directly to the release compiler dependencies.
