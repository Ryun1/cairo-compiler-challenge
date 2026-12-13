# Independent checks for one-split debit chains

## Before capture

Compare the release compiler at bf7ad4e65 in workspace/payments against
its one-split successor in workspace/difference. Both trees and their
release tools are read-only. For directly widened operands on a checked
u256 subtraction chain, verify the complete emitted program across the
five unsigned source widths, mixed and repeated operands, and nearby
controls. An opening amount below 2¹²⁸ and only nonnegative debits mean
a failed prefix cannot recover. A failure represented by a negative
field residue must use the same exact panic payload, never leak a
wrapped word. Exercise residues near zero, near the field modulus, at
limb boundaries and at broad chain lengths. Check both halves of
success, range checks, hint operands and alternative branch witnesses.
Include meaningful operand and bytecode mutants. Keep this evidence
separate from the abstract prefix proof and from runtime claims.

## Findings

Captured release revisions bf7ad4e65 and b1b9f621e on an Apple M4 Max
(14 cores, macOS 15.3.1, Rust 1.97.1) in A/B/B/A order.
The matrix includes all 25 opening and debit width combinations drawn
from u8 through u128. These cases each subtract three independently
supplied amounts. Four further examples cover mixed widths, precomputed
conversions, repeated operands and the 256-charge cap. The two-charge
and reused-opening controls are unchanged in Sierra, CASM, hints and
assembled words.

| Example | Words before | Words after | Success RC before | Success RC after |
|---|---:|---:|---:|---:|
| Each three-charge function | 100 | 57 | 3 | 1 |
| Preconverted | 130 | 58 | 4 | 1 |
| Mixed widths | 160 | 59 | 5 | 1 |
| Repeated operands | 190 | 60 | 6 | 1 |
| Repeated 256 times | 7690 | 310 | 256 | 1 |

**Failure ordering matters for costs.** Each transformed underflow
requires three RC cells. The old code consumed one per prefix through
the first failure, hence first and second failures cost more RC cells
after the transformation. The new code also computes the remaining
subtractions in the field. The matching panic relies on the closed
region having no other observable effects. The counts are for the
standalone functions. This audit makes no timing or proving claim.

## Assurance

* [Encoding.lean](Encoding.lean) uses the [u128 split
  proof](../sumproof/Casts.lean) to establish the unique outcome and
  checked cells for **every admissible** branch flag, quotient and
  remainder. It also proves uniqueness of each backwards field
  subtraction for canonical inputs and relates the constraints to the
  final field fold. The separate prefix theorem is responsible for
  connecting that fold to the original source language.
* [review.py](review.py) checks the complete numeric Sierra parameter
  and return types, validates the hint positions and operands, and
  generates one Lean kernel equality per transformed image. Each
  equality binds the actual assembled words to the input arity, ordered
  operand indices, split, both exits, pointer updates, literal panic
  payload, helper calls and allocation code. All 1912 candidate words
  match. This is a template proof and a separate constraint theorem.
  The interpretation of instruction fields and the link between the two
  are reviewed and exercised by the Python checker.
* [evaluate.py](evaluate.py) adapts the independent [word
  interpreter](../chunkcheck/machine.py) to straight debit functions.
  It executes both releases from PC zero and checks every RC value,
  both result limbs and the allocated one-element panic array. Of 4229
  transformed input pairs, 1943 returned successfully and 2286 panicked.
  Another 201 control pairs matched. On the 256-charge example each
  possible first underflow index was exercised. Negative values include
  P−1 and P−2 on every image and residues near limb boundaries. The
  only instruction per transformed image not reached by normal inputs
  is the impossible zero-quotient assertion. Each was reached by
  deliberately malformed hints.
* 1364 runs with noncanonical true flags preserved all outputs.
  1936 single-flag and split edits were rejected by RC or memory
  constraints. A further coordinated witness on each image tried to
  represent zero by P = A × 2¹²⁸ + 1. At q=A, one must have r=0.
  The real code rejects r=1. Relaxing the special RC displacement by
  one admits the false panic, a concrete negative test. In total 203
  code or hint edits, including that change, altered the observed
  semantics or violated a checked invariant.
* Assumptions include the typed caller, immutable segmented memory,
  field and range-check semantics, fresh panic segment, correct parser
  and assembler, and the source obligations of the eligibility pass.
  The finite replay exercises that correspondence. It does not prove
  the compiler, assembler or interpreter correct for arbitrary programs.

## Reproduction

Run from the challenge root with Python 3.14 and Lean 4.36.

```sh
python3 rounds/differencecheck/review.py
python3 rounds/differencecheck/review.py --rebuild
```

The first command reviews [the pinned programs](programs.json).
The second repeats all four passes. It requires both clean checkouts
and their release cairo-compile and sierra-compile binaries, including
the corresponding Cargo rlibs and fingerprints. Each assembly capture
must match the release backend's CASM text. The rebuild compares
complete programs, including numeric Sierra IDs, so toolchain and
interning differences may require investigation.
