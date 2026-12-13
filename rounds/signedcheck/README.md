# Signed arithmetic assembly checks

## Plan recorded before running

Compare the existing release at dd1a93fa7 (commerce) with the candidate in
workspace/signed. Widened signed additions and subtractions whose interval is
contained in the result type should emit plain field arithmetic. Expect fewer
range checks, branches and hints. Ordinary overflow checks must survive when
bounds touch an invalid endpoint. Escaping bounded values must retain their
signed encoding and meaning in subsequent checked arithmetic.

Capture standalone Cairo programs in A B B A order on one host. Check raw
compiled instructions, hint operands and resulting ABI frames on both sides.
Include all widening pairs, both operators, negative field encodings,
inclusive endpoints, an escaping intermediate and unsafe controls. Check
the exact panic data, range-check updates and rejection of invalid branch
choices. Use an independent mathematical model for the expected results.
This is a narrow release-assembly check. It does not establish arbitrary
program equivalence, prove the compiler or measure proving time.

## Reproduction

From the challenge root run

```sh
python3 rounds/signedcheck/review.py
python3 rounds/signedcheck/review.py --rebuild
uvx --offline ruff check rounds/signedcheck
uvx --offline ruff format --check rounds/signedcheck
```

The first command uses the committed, deterministic inputs, Sierra, CASM,
words and hint strings in `programs.json`. It needs Python, Lean and a
writable scratch directory under `workspace/signedcheckrun`. The second
additionally needs the two clean compiler trees and their release artifacts
at the revisions in `record.py`. It links a sidecar against each CLI's
actual Sierra artifact fingerprints, cross-checks its printed CASM against
`sierra-compile`, compiles the 56 examples in A B B A order and compares
the complete program objects. The compiler and dependency hashes record
the capture environment. Reproduction compares outputs and input scripts,
allowing the local rebuild to have different binary hashes.

## Recorded release result

The comparison is dd1a93fa7 to 50cf47d0d on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, Python 3.14.6, Lean 4.36.0. Forty-two functions lost 46
three-way overflow checks. Thirty-eight lost their RangeCheck implicit
entirely. The four remaining functions have an escaping intermediate
followed by an operation that can still panic. Two also return the
intermediate. Fourteen unsafe controls, including 12 one-past-endpoint
constants, retained identical Sierra, CASM, words and hints.

| Standalone function | Whole image words A → B | Executed instructions A → B | RC cells A → B |
| --- | ---: | ---: | ---: |
| i8 pair added in i16 | 66 → 6 | 12 → 4 | 2 → 0 |
| i64 pair subtracted in i128 | 63 → 6 | 10 → 4 | 1 → 0 |
| Four i16 inputs accumulated as x+y−z+t in i64 | 162 → 8 | 24 → 6 | 6 → 0 |
| Reused i32 difference and tuple return | 161 → 7 | 24 → 6 | 6 → 0 |
| Checked i16 suffix with tuple return | 118 → 66 | 18 → 13 | 4 → 2 |
| Checked i128 subtraction with a bounded RHS | 113 → 64 | 14 → 11 | 2 → 1 |

Executed counts are zero-input success paths in the independent instruction
interpreter. Image size includes each standalone function's panic helpers.
An application can share helpers. The changed images total 3,137 → 507 words.
The interpreter reached all 328 candidate instructions in those images,
including both signed failure continuations. The totals do not predict
transaction, contract or prover cost.

## Assurance boundary

* `Encoding.lean` proves the field equation for addition, unique canonical
  solutions for backwards subtraction, and injectivity on the signed domain.
  For half-width h and −2h ≤ v < 2h it proves the success, underflow and
  overflow RC predicates partition the domain. It proves every passing
  pair of flags chooses the intended branch, even if a true flag is any
  nonzero field element. The second flag only matters on the first test's
  false edge. The full i128 case uses a single success RC cell.
* `Templates.lean` reconstructs the encoded words, including return frames,
  relocations, the checked suffix, both panic labels and allocation helpers.
  The driver uses kernel evaluation to compare every changed image to its
  template. Templates and path equations are separate obligations. Matching
  a template to its mathematical meaning and the interpreter's instruction
  semantics remains a review boundary.
* `review.py` compares the declared Sierra ABI, operation order and type
  arguments with independently computed operand intervals and all emitted
  BoundedInt endpoints. It checks the true implicit list on both arms.
  `evaluate.py` executes compiled instructions in the closed interpreter
  from `rounds/chunkcheck`. It validates the encoded inputs and outputs,
  success padding, tuple order, every RC cell and updated pointer, panic
  segment and exact signed failure label against unbounded integer arithmetic.
* The 139,789 changed-program input pairs include all i8 pairs at both
  operators widened to i16 and all i8 inputs at the six safe constant
  endpoints. Other widths use endpoint products and deterministic samples.
  There were 70,091 negative output cells and 312 panics. The 2,188
  additional control pairs include 69 panics. Among the changed examples,
  18,706 alternate true-flag replays passed and 32,862 forced wrong choices
  failed at a range-check write. Adversarial replays subsample the exhaustive
  grids. The matrix includes unsigned terms widened into signed arithmetic,
  both constant sides, cancellation and escaping values.
* The checker exercises 108 changes to operand references or constants,
  bounded types, hint offsets, failure data and RC constants. In each of
  four mixed images weakening each of three RC bounds by one actually
  admits a wrong branch at an endpoint. The original code rejects all 12
  witnesses. An early checker run addressed the RC instruction instead of
  the preceding bound literal for the success mutation and stopped at its
  slot assertion. Both offsets were corrected before the complete replay.

All claims assume typed inputs, the Cairo field, segmented memory and
standard range checks. The new internal implicit ABI requires a matching
compiled caller. There is no public contract ABI or gas measurement here.
The verifier does not trust the source compiler to choose expected return
values, but still relies on the fixture generator, assembly reader, checker
and their correspondence with the real VM. No new backend capability is
assumed.
