# Decode dynamic bounded division in the compiled staking path

Before measurement. Extend the constant-divisor word checks in
[ratiocheck](../ratiocheck) to each of the three dynamic algorithms
in [weighted](../regions/weighted). Start with the retained standalone
weighted output from 900df2e9a. Inspect an unchanged staking class from
the same release or a clearly identified integrated compiler, if the
target preparation and release artifacts are available.

Verify actual instruction words and hint addresses, allowing
relocation among earlier AP and FP inputs and RC offsets. Track the
selected quotient cap, the fourth range check where present and every
possible comparison flag, including both admissible choices on an
overlap. Require each accepted schedule to establish the Euclidean
quotient and remainder, with normal witnesses for every typed input.
Check no alias with fresh cells or range-check storage, and verify the
downstream binding when available. Preserve rejected layouts and
distinguish standalone, class-specific and mathematical evidence.

Do not generalize a window proof to the whole contract or to arbitrary
compiler output. Class-level execution, proving time, Starknet
admission and gas pricing are outside this review. Leave all compiler
trees, class sources, existing models and judges unchanged.

## Recorded compiler and artifacts

The candidate is 900df2e9a036807b1b7c88a20866b99939d477c0, unchanged.
The seven [standalone helpers](../regions/weighted/assembled.json) are
the existing accepted images. `export.rs` linked against that compiler's
release graph and compiled the unchanged, locally prepared staking
project twice. Both captures agreed, including the debug references
and annotations. The compiled hash and size matched the independent
[project receipt](../regions/weighted/project.json).

The retained `class.json.gz` contains the whole 71,316-word Staking
class, structured hints, statement metadata for bounded divisions,
and the complete ordinary call table. The Python audit compares all
403 function boundaries with bytecode segment lengths. Each of the
1,446 reported direct calls has an actual two-word call instruction
and resolves modulo the field prime to its declared entry. The
`get_stakers` selector lands at function 31. Its statically reachable
set has 51 functions, including this path to all six dynamic sites.

| Source function | Call word | Target function |
| ---: | ---: | ---: |
| 31 | 4,675 | 122 |
| 122 | 25,398 | 256 |
| 256 | 51,707 | 360 |
| 360 | 65,167 | 392 |

This is call-graph evidence. It does not show how many times the
path runs, or validate storage and system calls leading to the helper.
The capture digest for the canonical result is
`61da963cb4f7d87b62ec9b7ef728b59ec130944e59ff564592b4b834de2c4f56`.

## Instruction-window proof

`Facts.lean` characterizes all accepted quotient, remainder, remainder
plus one, gap, product and shifted limit cells, including the field
residues of intermediate additions and products. The type system can
represent the divisor 2^128. This inclusive endpoint is admitted. The
bound behind the small divisor case is d × 2^128 < P. The other two
methods enforce cap × 2^128 < P with one further 128-bit check.

For the split method either the divisor or the quotient must be
smaller than the cap. When both are smaller, both selections are valid.
Only nonzeroness of the selection matters. A prover may use P−1. The
two selections can consume different legal range-check values, while
the returned quotient and remainder remain unique. Omitting the limit
check would permit dividing P in place of zero for large denominators.

`Decode.lean` parses the concrete instruction and immediate words using
the previous arithmetic and range-check decoders. It checks relative
jumps and both paths through the fourth check. The semantics read the
input expressions at their actual AP displacements, including the
AP-relative RC bases of the second Staking group. `Typed.lean` binds
these to typed intervals, nonzero denominators, hint operands and PCs,
the RC result and both output references. It proves availability of a
satisfying stack extension and uniqueness of the returned values for
all admissible prior memory. The memory model assumes fresh disjoint
stack and builtin storage. RC checks project out the values in those
successive fresh cells. Prior stack operands may coincide with one
another. Neither may coincide with the builtin pointer.

| Dynamic method | AP change | RC cells | Standalone | Staking |
| --- | ---: | ---: | ---: | ---: |
| KnownSmallRhs(None) | 5 | 3 | 14 | 4 |
| KnownSmallQuotient | 6 | 4 | 5 | 2 |
| KnownSmallLhs | 7 | 4 | 2 | 0 |

Lean checked all 27 dynamic sites, covering 255 words and 29 hints.
The four additional bounded divisions of the class have constant
denominators and reused the [constant window checker](../ratiocheck).
None is reachable from this entry in the extracted graph. Three
additional synthetic register and endpoint controls cover earlier AP
operands and large RC displacements. These are separate from emitted
sites. The independent encoder rejected 18,999 altered windows across
the 30 dynamic cases. Lean checked 18 deliberate rejections directly.
The generated Lean obligations have SHA-256
`fab1a346ae09eeb580b4acf3b4352876a42134a2e8a118267ef08bafb768d7ec`.
The checker accepts only propositional extensionality, classical
choice and quotient soundness as dependencies.

## Surrounding function

`Stake.lean` proves the mathematical composition of both scales for
arbitrary u128 amounts and totals, including every admissible choice
at both narrowing, division and final addition checks. The first
zero total fails. A zero second total contributes zero. Each quotient
must fit before the next stage begins. A failed option unwrap and
final overflow are distinct outcomes in the model. The proof uses
the actual weights 7,500,000,000 and 2,500,000,000. It assumes that
the surrounding control flow realizes this model.

`staking_word.py` separately executes the actual 221-word function
and all four reachable panic routines. These 604 concrete calls
use explicit typed frame inputs and include boundary values that a
particular deployed contract state might never supply. Their ordered
RC traces, final pointers and values agree with an independent
integer calculation. There were 496 normal results, 54 division by
zero panics, 44 failed option unwraps and ten final addition overflows.
Nonzero flags could be replaced by P−1 without changing any result.
All 9,568 distinct witness changes failed an actual assertion or range
check. A first version of the harness incorrectly expected every lift
of the numerator by P to alter the witness. In 248 cases dividing by
one left the field assignment identical. The revised check verifies
identity of the entire memory assignment and reports these separately.

The interpreter visited 156 of 162 instructions. Both failed narrowing
handlers include three instructions for a maximum high limb or a
zero high limb. `Dynamic.Stake.split_exact` excludes those limb cases
under the proven size bound, and the harness separately verifies the
six raw instructions. This replay does not constitute an all-input
proof of the surrounding bytecode. The trust boundary includes source
selection, Python extraction, compiler reference metadata, the chosen
instruction semantics, the range-check builtin and the typed external
frame. No prover, AIR, gas or complete state transition is certified.

## Reproduce

Use Python 3.14 and Lean 4.36 from the challenge root. The first
three commands are offline and require no compiler build. The last
uses the existing weighted release libraries and prepared staking
project to regenerate the artifact in a temporary directory. It refuses
to overwrite a differing retained result.

```sh
python3 rounds/divisioncheck/capture_class.py
python3 rounds/divisioncheck/verify_dynamic.py --lean
python3 rounds/divisioncheck/staking_word.py
python3 rounds/divisioncheck/capture_class.py --capture
```

To reuse the verifier, pass a statement row from `export.rs`, integer
class words and structured class hints to `dynamic_window.from_row`.
It returns a verified `Window`. Supply an iterable of windows to
`verify_dynamic.certify` to have Lean independently check the
corresponding word obligations. For a standalone assembly with known
ABI, use `verify_dynamic.standalone` as an example.
