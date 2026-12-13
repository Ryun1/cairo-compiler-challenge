# A single exceptional signed endpoint in existing Sierra

## Scope before paired measurements

The initial hand-authored Sierra smoke test used two half-width signed
products and a sum, then bounded_int_trim_max on the sole positive
outlier. The independent gas-checked assembly driver and CLI accepted
all four output widths. Extend this test to explicit wrapped arithmetic
outputs and the opposite endpoint. Compare hand-authored Sierra pairs
on the pinned linearmul release (27cd1388f) without editing the compiler.
Verify success, below and above labels and exact returned signed values,
including observable wrapped MIN or MAX, and preserve all original
argument and result slots except the eliminated RC implicit. Include
the equal-endpoint failure case that must survive even when later
cancellation could restore a typed value. Retain any unfavorable results.

This checks availability in the actual backend, with typed operands and
bounds. It does not add or enable a production lowering rule. The source,
target-policy and application questions remain separate.

## Results

All 24 pairs specialized and compiled on 27cd1388f, in A B B A order on
an Apple M4 Max with macOS 15.3.1 and Rust 1.97.1. The CLI and a separately
linked assembly driver agreed on the CASM. A second capture reproduced all
programs, dependencies and negative results. Both versions return a u8
status (0 in range, 1 below, 2 above) and the actual wrapped signed value.

| Hand-authored wrapper | Words | Steps in range | Steps on exception | RC in range | RC on exception |
|---|---:|---:|---:|---:|---:|
| ± signed bit, i8 through i64 | 41 → 14 | 10 → 6 | 10 → 6 | 2 → 0 | 1 → 0 |
| ± signed bit, i128 | 40 → 14 | 9 → 6 | 10 → 6 | 1 → 0 | 1 → 0 |
| Two half-width products, sum i16 through i64 | 43 → 16 | 12 → 8 | 12 → 8 | 2 → 0 | 1 → 0 |
| Two i64 products, sum i128 | 42 → 16 | 11 → 8 | 12 → 8 | 1 → 0 | 1 → 0 |

Steps count executed instructions including return in the independent
interpreter. These are isolated entries with the bounded input type
already available and no adaptation cost. They do not measure gas,
wall time, proving time or generated application code.

* Lean 4.36.0 checks the arithmetic envelope for either sign of the bit,
  as well as the product sum. It proves that the field test detects the
  sole exceptional value and that the branch and encoded result match
  for every pair of baseline flags satisfying its RC constraints.
  It also checks all 48 word arrays against parameterized templates.
* The independent interpreter exercised 11,944 input pairs, including
  all i8 inputs in each bit case. The 14 high and 10 low exceptions
  returned their exact wrapped extrema. Every candidate instruction
  and 435 of 603 baseline instructions were reached. The second
  exceptional direction in each baseline is unreachable. The
  interpreter rejected 702 bad branch witnesses at an RC access and
  detected 48 edits to status or wrapped results.
* A second outlier makes one trim insufficient. For inputs in [0,2]
  instead of [0,1], the actual Sierra registry rejected all ten
  overwide upcasts after a single trim across five widths and both ends.

The correspondence between the template operations and the arithmetic
model, the assembler and the independent interpreter remain trusted.
Word equality and the arithmetic theorems do not constitute an end-to-end
proof about the Cairo VM. This does not establish the source compiler's
eligibility test or the safety of eliminating an earlier failure.

## Reproduction from the challenge root

Run `python3 rounds/endpointcheck/check_trim.py` for the offline gate.
Add `--rebuild` to repeat both captures with the pinned clean
`workspace/linearmul` release binaries and matching dependencies.
