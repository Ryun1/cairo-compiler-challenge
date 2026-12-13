# Verification of signed multiply narrowing

## Before measurements

Compare workspace/signedjoins (96339fde8) with workspace/signedmul.
A signed wide multiplication followed by a guaranteed narrowing should
emit an exact field product and lose its overflow machinery. Keep every
needed wide value, subsequent effect, unchecked predecessor choice and
independent failure. Include mixed signs, exact signed endpoints, negative
coefficients and wide escapes. Check unsafe or unsupported examples where
the narrowing must remain, and keep any regressions.

Collect standalone Sierra, emitted assembly, words and hint strings in
A B B A release captures. Check complete functions with a mathematical
oracle, including all signs and conditional paths, negative field residues,
RC effects, typed outputs, exact panic data and malformed hints. Use
Lean to evaluate transformed words where possible and independently
verify the resulting expression for arbitrary inputs. Scope is the
recorded closed functions and typed frames, excluding application or
proving cost and universal compiler correctness.

## Replay

From the challenge root run

```sh
python3 rounds/signedmulcheck/review.py
python3 rounds/signedmulcheck/review.py --rebuild
uvx --offline ruff check rounds/signedmulcheck
uvx --offline ruff format --check rounds/signedmulcheck
```

The first command needs only Python, Lean, the committed files and scratch
space under `workspace/signedmulcheckrun`. The optional rebuild requires
the release artifacts of both pinned compilers. It checks the assembled
output against both the sidecar and standalone Sierra CLI. Complete
programs, compiler pins, library and source hashes and A B B A fingerprints
are stored in `programs.json`. Rebuilds compare source and output objects
and may have their own local binary hashes.

## Release observations

Run at 96339fde8 and 1acfaf9f2 on Apple M4 Max, macOS 15.3.1, Rust
1.97.1, Python 3.14.6 and Lean 4.36.0. Instructions and RC counts are
from the independent interpreter on zero arguments, with the selector
range when applicable. Words count the complete standalone functions
including their private helpers.

| Program | Words A → B | Instructions A → B | RC cells A → B |
| --- | ---: | ---: | ---: |
| Two i8 values multiplied in i16 | 52 → 7 | 12 → 5 | 2 → 0 |
| Returning both i32 and original i64 product | 51 → 6 | 12 → 5 | 2 → 0 |
| Select then multiply, return product and adjusted i64 value | 138 → 14 | 27–28 → 8–9 | 6 → 0 |
| Two i8 products accumulated in i16 | 131 → 68 | 24 → 14 | 6 → 2 |
| Two i16 products accumulated in i64 | 131 → 8 | 24 → 6 | 6 → 0 |
| Return i128 product after a checked i64 addition | 102 → 66 | 18 → 13 | 4 → 2 |
| i16 inputs, x·y − z·t + 3·z − 5·x in i64 | 285 → 14 | 50 → 10 | 14 → 0 |

The 34 changed images lost 46 narrowing checks and nine further signed
operations' checks. Twenty-five lost the RC implicit entirely. Total
standalone words fell from 3,039 to 809. These are local observations,
sensitive to helper sharing and subsequent calling conventions. Recompiling
callers matters when the implicit argument list changes.

All 10 controls had identical Sierra, hints, assembly and encoded words.
Nine cover general i16, i32 and i64 products or near-miss positive and
negative coefficients. Their 405 concrete input pairs include 132 exact
overflow panics, even where the mathematical product is too negative.
The last control is i64 operands widened to i128. That uses a separate
multi-limb implementation. The checker compares its complete output and
ABI statically and excludes it from instruction replay. The first scratch
attempt at exposing a wide value invoked an internal helper rejected by
the frontend. The recorded kernels use the public WideMul trait.

## Assurance

* The driver inspects typed input and return declarations, exact endpoints
  of all BoundedInt types, checked versus bounded operations and the actual
  hint operands. The downcast's second test uses a biased value, unlike a
  signed add/sub. `Products.lean` proves the exact admissible hint predicate
  including this distinction and allowing arbitrary nonzero true flags.
* For all 37 changed selector paths, Lean kernel evaluation reads the raw
  words and symbolically checks the ordered multiplication operands, fresh
  product slots, branch-dependent copies, arithmetic and success outputs,
  or operands at the start of one remaining checked suffix. The complete
  suffix must match the signed template with the corresponding label,
  RC position and result order. This checks wide results both immediately
  and when live across a separate operation that can still fail.
* For each such path the checker also generates a typed arithmetic theorem.
  Given the decoded product equations and typed inputs, it uses the four
  corners theorem in `rounds/signedmul/Product.lean` to prove every product
  bound, then proves each intermediate expression fits its intended type.
  The final checked sum can leave the type. For two signed products accumulated
  at exactly twice the input width, Lean proves underflow unreachable while
  concrete execution reaches overflow. Both products of two minimum operands
  make the sum one past the positive endpoint.
* The independent instruction interpreter replayed 86,077 changed pairs,
  including every i8 pair widened to i16, 42,329 negative output cells and
  419 exact panics. It checked actual RC values and returned pointer, both
  ABI frames, hint order and location and selector choices. It reached
  502 of 538 instructions. The remaining 36 are on impossible underflow
  paths in the three checked dot-product kernels. The full images, including
  those words, were checked against the signed templates.
* Sampled replays on the changed kernels rejected 45,886 incorrect branch
  choices at RC writes and accepted 11,135 nonbinary true-flag traces.
  Nine dynamic controls added 1,620 rejections. The 117 edits replace
  multiplications with additions, change a bounded endpoint, remove the
  bias from a second comparison or replace a live wide result by the sum.

These checks trust the expected-expression generator, the correspondence
between the small decoder and real instructions, and the meaning of the
verified suffix templates. Arithmetic and encoded expressions are separate
Lean obligations. Concrete execution checks their composition on the
recorded cases. The proof boundary excludes the full VM and prover performance.
