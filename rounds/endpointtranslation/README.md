# Endpoint exclusion in compiled Cairo

Before comparison. Check emitted code from the lowering experiment
against linearmul at 27cd1388f using the same Cairo on both sides, in
A B B A order. Retain both successful rewrites and unsupported or
rejected cases. Include signed increments and decrements across all
widths with both operand signs and both arithmetic operations, widened
dot products with and without shared inputs, and controls with at least
two exceptional values. Check checked arithmetic and separately expose
both the wrapped result and its overflow flag. Preserve the first panic,
status and payload before any later algebraic cancellation. Test the
actual branch decision and result on assembled words and inspect the
Sierra evidence. Keep these results separate from hand-authored Sierra
in endpointcheck and from VM benchmarks.

## Responses from the release compilers

Of 74 standalone Cairo callers, 44 changed at 44d78803a. Their combined
images shrank from 2,425 to 1,035 words. The ten literal-1 additions and
subtractions already used a trim on the original input. The twenty
literal ±2 operations retained their checked branches for both exceptional
values. These thirty controls preserved Sierra, CASM, entry metadata,
words and hints exactly.

| i128 caller | Words | Normal steps | Exceptional steps |
|---|---:|---:|---:|
| x.overflowing_add(1), pre-existing trim | 14 → 14 | 5 → 5 | 5 → 5 |
| x.overflowing_add(−1) | 43 → 15 | 10 → 6 | 14 → 6 |
| Widened i64 plus large offset, wrapped pair | 43 → 15 | 10 → 6 | 13 → 6 |
| Widened i64 minus large offset, wrapped pair | 43 → 15 | 10 → 6 | 14 → 6 |
| Sum of two i64 products, wrapped pair | 47 → 20 | 12 → 9 | 15 → 9 |
| Same sum, checked then subtract second product | 65 → 34 | 12 → 10 | 22 → 18 |

The offset is 2^(w−1) − 2^(w/2−1) + 1. It places exactly one widened
input outside the target interval after arithmetic. The sum also
worked with a shared input x·y + y·u. All changed callers lost their
one or two RC writes and no longer had an RC implicit. Steps include
return in the independent interpreter. They exclude caller overhead,
transaction context, target gas cost and proving.

## Assurance

* The gate checks typed Sierra signatures, signed operation or trim
  direction, exact hint operands and PCs. It symbolically executes 300
  assembled paths in Lean, including both directions of every retained
  failure check, even the infeasible ones. It verifies the expression
  tested for zero, the return stack (including actual wrapped value and
  boolean flag), every RC, panic payload and helper dispatch on each path.
  Identical controls are checked once.
* Each of 44 changed callers also has a generated proof relating the
  recovered comparison and zero-test operands to the typed source
  expression. Callers.operands proves that under the RC constraints,
  arbitrary baseline flag values give the same status and wrapped
  result, equal to signed reduction modulo 2^w with the correct bit.
  A separate theorem treats the restoration case. Its later subtraction
  would be safe, but an earlier overflow still has to panic.
* Concrete paired replay covered 34,306 changed inputs, including 18
  exact panic returns and 26 wrapped exceptions, plus 3,240 controls.
  All 663 instructions in changed candidate images and 1,154 of 1,517
  in their baselines were reached. All i8 scalar arguments were swept.
  In 336 runs with incorrect branch flags a range constraint failed.
  The gate detected 114 edits to changed code and 30 to pre-existing
  trims, covering endpoint constants, actual wrapped values, boolean
  flags and panic messages.

The generator maps the Cairo examples to mathematical expressions and
typed input assumptions. The mapping, exact hint parser, symbolic
decoder's correspondence to the VM and inherited interpreter remain
trusted. Neither the Rust optimizer nor a whole Cairo compilation is
formally verified by this test.

## Reproduction

Run `python3 rounds/endpointtranslation/check_calls.py` from the
challenge root for offline replay including Lean. Append `--rebuild`
to repeat the A B B A capture with pinned `workspace/linearmul` and
`workspace/endpoint` and their original release dependencies. The CLI
and a separately linked assembler agreed on CASM. The host was an Apple
M4 Max running macOS 15.3.1, Rust 1.97.1, Python 3.14.6 and Lean 4.36.0.
The second A B B A capture reproduced the recorded artifacts exactly.
