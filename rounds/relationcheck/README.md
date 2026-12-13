# Checked signed cancellation

## Before comparison

Compare release 0c9651fc5 (signedreturn) with 3bbc7bd24 (relation)
using A B B A captures of standalone functions returning every intermediate.
A checked operation's equation is valid on its success edge. Reusing a
typed result related by that equation may eliminate a later check. The
first failure, overflow direction and effect order must survive. Test
all signed widths including reversed terms, aliases and opposite signs,
sums whose final value fits but whose intermediate would overflow, and
joins after a logged write. Preserve distinct terms and potentially
overflowing negation. Include the half-width product callers previously
measured in signedparamscheck. Keep a separate comparison for any
follow-on extending product recognition.

Check complete Sierra declarations and assembled words, malformed
witnesses and concrete typed frames. Use machine-checked arithmetic
and exact assembly checks within their stated scope. No prover-time
or whole-language claim is intended.

## Results on the first delta

All five widths (i8, i16, i32, i64, i128) behaved alike in eligibility.
Of 55 three-argument or logged programs, 45 changed, losing 55 checks
and reducing total standalone words from 8,588 to 5,706. Ten unsafe
or distinct controls stayed byte-for-byte identical. No speed estimate
should be drawn from adding instruction counts over this boundary grid.

| Call at (12, −4, 9), false where applicable | Words | Instructions | RC |
|---|---:|---:|---:|
| i32 return both a−b and (a−b)+b | 118 → 65 | 18 → 12 | 4 → 2 |
| Same with i128 | 112 → 62 | 14 → 10 | 2 → 1 |
| i32 restore both (a−b)−c+c and its sum with b | 238 → 126 | 32 → 20 | 8 → 4 |
| Same with i128 | 226 → 120 | 24 → 16 | 4 → 2 |
| i32 write a−b, join, add b, restore a | 211 → 164 | 34 → 28 | 6 → 4 |
| Same with i128 | 202 → 158 | 28 → 24 | 3 → 2 |
| i32 (a−b)−a, potentially −MIN | 108 → 108 | 18 → 18 | 4 → 4 |

Each figure starts at the typed entry frame and includes the return.
A negative subtraction term matters. For example (−1−MIN)−(−1)
reaches its second operation with MAX, then overflows. The control
retains both checks. The join cases keep the check on y+b even when
y can be c instead of a−b. Both upper and lower exits remained live
there. Reuse affects only the separate restoration of (a−b)+b.

### Six-output product controls

At (7, 5, −13, 17), each i32 and i64 half-width wrapper drops from
38 to 31 instructions and 4 to 2 RC. The same program's wide entry
drops from 100 to 88 instructions and 30 to 26 RC. The program shrinks
from 868 to 714 words. All-minimum inputs still fail at the final
sum. The i128 program remains entirely unchanged at 1,065 words,
39 instructions and 2 RC for the wrapper and 642 instructions and
141 RC for the wide entry. The preexisting i128 helper computes
multiple independent products, unlike the shared i32 and i64 products.

### What has been checked

* `Paths.lean` evaluates actual linear program words with affine expressions
  in three signed inputs. It tracks the AP stack, typed frame, branch
  offsets, calls and returns, all RC cursor accesses, the log and panic
  payload. Saved return addresses are modeled separately. Each hint
  site, its input expression and its role as range or direction test
  are checked. Hint bits select paths without becoming ordinary data. Missing writes, unexpected
  memory accesses and unsupported instructions cause rejection.
* `trace_lean.py` checks 134 complete symbolic traces per width. These
  cover the success path and both failures of every retained check,
  for each log selector and both revisions where changed. Identical
  controls are checked once. These are syntactic alternatives. Some
  failure alternatives cannot satisfy their RC obligations. The
  symbolic equations specify what the corresponding paths would do.
* The arithmetic checks independently match each affine form to its
  source expression. Every retained operation on typed inputs produces
  a value in the signed guard envelope. A discarded result equals an
  earlier argument or intermediate, and is typed once that witness is
  typed. The RC bias, signed branch, and field arithmetic theorems justify
  the range and equation checks for arbitrary integer arguments. This
  relies on the typed entry assumptions and successful prefix. It never
  treats an operation that already failed as a source of facts.
* The independent interpreter ran 19,200 changed linear pairs, with
  7,547 matched panics (4,880 first and 2,667 later), 2,828 writes and
  300 panics after writes. It covered 3,524 of 3,579 candidate instructions.
  Some log failure code is unreachable. Ten unchanged controls added
  3,840 pairs including 1,444 panics. The three product programs added
  4,080 pairs including 1,608 panics across both public call routes.
* Wrong branches failed RC in 3,228 changed and 640 control trials.
  Tests detected 185 edits to return operands, RC offsets, messages,
  branch targets and logged addresses. The arithmetic and symbolic
  path checks are machine-checked separately. The Python association of
  cases and expected paths, source correspondence, hint parser and
  interpreter-to-VM refinement remain trusted. The six-output product
  tests are concrete replay and structural checks outside the linear
  symbolic proof.

## Reproduction

Run `python3 rounds/relationcheck/validate_linear.py` from the challenge
root. It uses Python 3.14.6 and Lean 4.36.0. Append `--rebuild` for
fresh A B B A captures with both release worktrees and original
dependencies. The recorded A B B A passes and their repeat matched on
Apple M4 Max, macOS 15.3.1, rustc 1.97.1. `images.json` holds all 58
sources, complete Sierra, CASM, words, hints and offset metadata.
