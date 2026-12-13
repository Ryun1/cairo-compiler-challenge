# Signed control-flow joins

## Scope recorded before measurements

Compare workspace/signed at 50cf47d0d with workspace/signedjoins. Expected
mechanism is transport of bounded values across every predecessor, preserving
which value was selected while removing subsequent three-way overflow tests.
Check actual assembly and hints, negative field encodings, tuple order,
copies of live inputs and joined values, nested arithmetic, residual panic
behavior and RC state. Exercise all boolean selector combinations under
typed arguments. Include controls with a single unsafe predecessor and
operators that may overflow after a safe join. Keep any regressions.

Use interleaved release captures on one machine. Validate with an independent
closed-subset interpreter, exact program declarations and an arithmetic
oracle. Input and path coverage, code size and executed instruction counts
apply to these closed functions. The checks do not model downstream callers
or provide end-to-end proving costs.

## Reproduce

From the challenge root run

```sh
python3 rounds/signedjoincheck/review.py
python3 rounds/signedjoincheck/review.py --rebuild
uvx --offline ruff check rounds/signedjoincheck
uvx --offline ruff format --check rounds/signedjoincheck
```

The first command reads the committed Sierra, assembly, hint strings and
word images. It needs Python and Lean, plus writable scratch at
`workspace/signedjoincheckrun`. The optional rebuild needs both clean
compiler trees with the matching release artifacts. It links a read-only
assembler with the CLI's Cargo fingerprints, checks both CASM entry
points, and reproduces all four A B B A captures. Inputs, compiler and
library hashes, host and complete program objects are in `programs.json`.

## What changed

On an Apple M4 Max, macOS 15.3.1, Rust 1.97.1, Python 3.14.6, Lean 4.36.0,
compilers 50cf47d0d and 96339fde8 gave the following standalone images.
Instruction and RC counts are the closed interpreter's zero-input success
paths over all selectors, given as a minimum–maximum when paths differ.

| Kernel | Words A → B | Instructions A → B | RC cells A → B |
| --- | ---: | ---: | ---: |
| i8 to i16, choose sum or difference | 72 → 12 | 14–15 → 6–7 | 2 → 0 |
| i8 to i16, nested selection and tuple output | 177 → 17 | 23–25 → 8–10 | 4 → 0 |
| i64 to i128, nested selection and tuple output | 168 → 17 | 19–21 → 8–10 | 2 → 0 |
| Two joined i16 variables used in both orders | 126 → 15 | 21–22 → 8–9 | 4 → 0 |
| Mixed i64 and u64 inputs widened to i128 | 68 → 11 | 12–13 → 6–7 | 1 → 0 |
| Checked i16 suffix, returning the intermediate too | 114 → 72 | 20–21 → 15–16 | 4 → 2 |
| Checked i128 subtraction with the intermediate on the right | 109 → 70 | 16–17 → 13–14 | 2 → 1 |

The 36 changed images total 3,976 → 748 words, losing 60 three-way
overflow sites. Thirty-two no longer require a RangeCheck implicit.
Each remaining changed image keeps one fallible operation. Six controls
retain identical Sierra, CASM, hints and words. Four select a constant
one unit beyond the safe endpoint. Two select an unrestricted wide
argument on one edge.

These images include standalone panic helpers. A larger program could
share helpers or have different costs for materialization. Recompiling a
caller matters because the internal implicit signature can change.

## Verification

* `Paths.lean` symbolically executes a closed subset of assembled words,
  decoding FP and AP operands, forward relative branches, both predecessor
  bodies, copies, literal values, and arithmetic in either assertion
  direction. Every branch uses a typed boolean fixed for that path.
  Numeric parameters remain free symbolic inputs. The backward assertion
  uniquely determines the subtracted value in the field. Expression
  evaluation agrees with the canonical encoding of mathematical integers.
* `proof.py` generates two proofs per changed selector path. Lean kernel
  evaluation checks the computed symbolic expressions for both returned
  cells or both operands entering the remaining checked operation. It
  matches a remaining checked suffix to the previous full signed assembly
  template with the RC slot shifted by one argument. A separate arithmetic
  proof shows the signed type bound holds on every expression subtree for
  **all** typed inputs, allowing the final checked operation the wider
  interval proved sufficient by `rounds/signedcheck/Encoding.lean`.
  All 100 paths passed. The checker audits the axioms of generated proofs.
* `review.py` checks the declared ABI, complete set of bounded intervals
  including joins, and expected number of checked call sites. It exercises
  150 edits to conditional and predecessor jumps, selector sources or
  declared bounds. Both skipping the true edge and executing both
  predecessor bodies can produce a wrong but well-encoded result.
* `replay.py` independently decodes every instruction, adds FP-relative
  conditional branches to the signed frame interpreter and executes the
  full function including residual RC checks and exact panic payloads.
  It reached all 504 changed instructions. There were 402,762 changed
  input pairs, including 393,216 exhaustive i8 cases across the simple and nested
  kernels and every boolean path. Results included 334,488
  negative cells and 648 panics. The controls added 1,812 input pairs and
  144 panics over 12 selector paths. Sampled adversarial replays on changed
  pairs rejected 40,840 wrong branch choices at an RC write while accepting
  13,332 alternate true-flag traces. Every mixed suffix reached underflow
  and overflow on every boolean path.

The pure-path proofs check the raw assembly in this specified subset.
Trust still covers the source-to-expected-expression generator, correspondence
of the subset decoder and signed suffix template to the VM, and the typed ABI.
The interpreter checks concrete memory and all failure continuations.
These checks do not certify arbitrary Cairo code or the whole compiler.
