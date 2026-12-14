# Check the unsigned balance compiler output

Before the run. Compare zenith, balanceplan and balanceform on
[the balanceplan program](../balanceplan/fixtures.py) and additional
adverse shapes. Independently recover the affine form from pre-serialization
CASM words. Check the whole terminal split, including negative field
residues, range-check sequence, limb and branch hints, AP/FP addressing
and panic returns. Compare source and target coefficients under arbitrary
typed inputs where possible. The source-level coefficient theorem is
separate. Probe same-SSA aliases, repeated operands, shared DAGs, scaled
and unscaled charges, the largest accepted coefficients and costs just
above them. Include mutations to inputs, coefficients, branch handling,
RC cells and return payloads. Preserve unsupported programs separately
from failures. Record nominal and adversarial witness assumptions.
Backend and project performance are outside this check.

## Independent replay

Run these commands from the challenge root. Only Python and the pinned
Lean 4.36.0 toolchain are needed. The first command compiles the proof
modules from source into a fresh temporary directory.

```sh
python3 rounds/balanceproof/prove.py
python3 rounds/balanceproof/replay.py
```

Use `prove.py --emit /tmp/balances` with a new directory to inspect
the generated modules instead. [images.py](images.py) records compiler
and release-tool digests, source files, Sierra, assembled words (signed
before field reduction), hint records and CASM. For a fresh capture run
`python3 rounds/balanceproof/images.py /tmp/another.json.gz` with
the three release worktrees and balanceplan serializer libraries
present. That path is optional. The ordinary replay uses only the
[retained capture](images.json.gz), SHA-256
`67e2a56606626ef50dc833cca74f575a7b9291e1c7f75da7f06b9ed360ada5cf`.
It covers 70 standalone functions in each compiler. The 61 methods
from balanceplan are split at their unmodified function boundaries.
The remaining nine exercise aliasing, asymmetric weights and sharing.

| Compiler | Changed from preceding | Whole functions certified | Words | Hints |
| --- | ---: | ---: | ---: | ---: |
| zenith 077c9d25b | — | 16 | 1,737 | 49 |
| balanceplan 97b23ccf0 | 22 | 38 | 3,312 | 115 |
| balanceform d1e8c021d | 40 | 48 | 3,075 | 153 |

Changes count differences in assembled words or hints. Of the final 70
functions, 47 changed relative to zenith and all 47 are certified.
The 48th certified image is an already fused, unchanged deposit.
The review fails if any changed function escapes the proof set.
The other functions have no wide terminal split and receive the
independent concrete replay. Counts are coverage, not execution costs.

## Proof boundaries

[Source](Source.lean) defines checked addition trees with shared
doublings, and ordered left subtraction chains. The former check every
addition, the latter stop at the first unaffordable charge. Typed
inputs, arity and a bound of 2¹²² expanded occurrences are explicit.
The maximum sum is below the Cairo prime. Even a negative balance of
magnitude 2²⁵⁰ has a residue above the single-limb success interval.
[Vector](Vector.lean) and [Tape](Tape.lean) independently recover
signed coefficients, including solving reversed subtraction assertions
over the field. A reused AP cell contributes on every edge and an
opening amount may also be a charge. There is no enumeration of
2¹²² copies. The match is against the whole expression.

[Shape](Shape.lean) requires the exact instruction words for those
registers and operations, bounded FP/AP offsets, a fresh destination
per step, a complete terminal frame and all hint arguments. The Python
decoder only proposes an arithmetic schedule for this comparison.
[Split](Split.lean) proves the field split and its RC sequence for
arbitrary comparison and limb witnesses, including the special ceiling
row for a shortfall of one. Both a single multiplier of 2¹²² and two
multipliers of 2¹²¹ are present. The 123rd doubling stays checked
separately and is included in the theorem. A constructed over-limit
multiplier is rejected.

The initial checker for one fused tape failed on `fork`, where the
compiler retains the checked opening pair before computing
28(a+b) + 8c. [Leading](Leading.lean) and [Fork](Fork.lean) now check
that extra guard, its RC position and the use of the retained cell.
Three apparent negative controls did change. Two separate debit
regions were each optimized across an intervening checkpoint, an
observable intermediate, or a checked restoration. [Control](Control.lean)
and [Branches](Branches.lean) verify these exact alternatives, including
the separate addition panic. The concrete decoder initially rejected
the checkpoint's FP-relative branch. The replay now handles that
encoding explicitly and checks its jump target. The right-associated
subtraction control remained unchanged.

The theorem assumes the extracted source specification, ABI and
capture faithfully describe the submitted inputs. The accepted CASM
templates define the local instruction model, including addresses,
control transfers, fresh allocation and return conventions. The proof
does not establish their refinement against an external VM or AIR,
or prove general compiler correctness. It assumes canonical typed
inputs, fresh non-overlapping stack, allocation and RC segments, and
sufficient execution resources. Gas and Starknet wrappers are outside
the model. The separate executable interpreter checks the templates
against actual instruction execution with these assumptions.

## Adverse evidence

- Lean rejects 17 direct word edits and 5 matching edits of both
  coefficients and reassembled code, including duplicated arguments
  and a one-unit change at the 2¹²² limit. The latter cases require
  mathematical disagreement with the source. Separate executable
  audits reject 16,248 bit edits (bits 0 and 63 of each word magnitude)
  and 317 hint removals.
- The independent interpreter matches all 5,297 calls per compiler,
  including 4,001 panics and 1,296 successes. All observed returns
  have a path-independent AP delta within their function. The 7,171
  calls through certified shapes also match the expected RC values
  and order. All 281 flipped comparison choices, 456 limb edits and
  268 attempts to represent a value plus the field prime fail. The
  260 repeats using the prime minus one for true retain their output.
- Of 5,938 instruction sites in certified images, concrete execution
  visits 5,717. The other 221 are the contradiction after an invalid
  witness and the unique ceiling-limb path where the expression cannot
  reach a shortfall of one. The replay checks these exact sets. The
  kernel comparisons include every instruction, including those sites.
