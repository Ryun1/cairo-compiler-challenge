# Signed i128 product verification

## Before measurements

Compare workspace/signedmul (1acfaf9f2) with workspace/wideproduct
(2c20b00c8). A typed bounded multiplication can eliminate the signed
magnitude machinery when both operands are known to fit. Check the
unchanged overflow boundaries, negative residues, product sign, repeated
and joined operands, and checked suffixes with exact typed frames.

Capture complete compiled programs in A B B A release order. Independently
decode emitted words, branch choices and hints. Use the signed magnitude
model and checks on real compiled programs to test removal and rejection
cases. Include inputs where the product is exactly ±2^127 and where a
general wide result has a nonzero high limb. Preserve unfavorable results.
This is a check on standalone functions and stated typed inputs. No
transaction cost, proof generation, production deployment or complete
compiler correctness claim is made.

## Follow-on scope recorded before its comparison

The first comparison uncovered a missed optimization when the product is
returned directly. Compare the same 59 sources between workspace/spectrum
(c06331688) and workspace/signedtail (d0e29dc13). Expect the 20 provable
scalar tail products to lose the magnitude helper. Every paired equivalent,
retained unsafe tail, nested product and mixed consumer must remain stable
on this delta. Check semantic outputs, declared implicit ABI, rejection of
wrong witnesses and coverage independently of the original comparison.

## Observed scope

The first 35 sources exposed the missed scalar returns. The final set
retains these programs and also observes each bare product by duplicating
its result. The second comparison starts from a later compiler. All 59
programs match exactly between the first candidate and that new baseline.
Do not stack the two percentages or count their overlapping controls twice.

| Standalone call on all-zero inputs | Words | Executed instructions | RC cells |
|---|---:|---:|---:|
| i64 × i64 returned directly, first delta | 161 → 161 | 54 → 54 | 12 → 12 |
| Same product returned twice | 174 → 6 | 59 → 5 | 12 → 0 |
| i32 inputs, (x × y) × z − (x × y) | 241 → 8 | 118 → 6 | 25 → 0 |
| Same expression with i64 inputs | 241 → 226 | 118 → 64 | 25 → 13 |
| Two i64 products summed | 241 → 65 | 118 → 12 | 25 → 1 |
| i64 × i64 returned directly, tail delta | 161 → 6 | 54 → 4 | 12 → 0 |
| i64 × (1 − 2^64) returned directly, tail delta | 162 → 7 | 55 → 4 | 12 → 0 |

The larger nested product retains its second multiplication and final
subtraction checks. A sum of two individually safe products can overflow.
The tail change closes all 20 eligible misses and leaves the other 39
programs unchanged. In particular both revisions preserve the full helper
for u64 × u64 and i64 × (−2^64), where the positive limit can be crossed.

| Changed cases only | First delta | Tail delta |
|---|---:|---:|
| Functions / paths / removed magnitude calls | 31 / 33 / 36 | 20 / 20 / 20 |
| Functions with no remaining checks | 26 | 20 |
| Sum of standalone words including private dependencies | 5,979 → 822 | 3,222 → 122 |
| Matched input pairs / exact panics | 8,602 / 404 | 1,354 / 0 |
| Negative output cells | 4,228 | 546 |
| Candidate instructions visited | 531 / 553 | 80 / 80 |
| Rejected malformed arithmetic witnesses | 5,426 | 1,440 |
| Unchanged controls / matched pairs | 28 / 2,582 | 39 / 9,830 |

Each row counts real assembled words or interpreter observations. The
standalone size totals repeatedly include shared helpers. Instruction
counts include the return from a preloaded typed frame. The sample
distribution targets boundary cases and does not estimate application
averages. No timing or prover speedup is inferred.

## What is checked

* `Limbs.lean` proves existence and uniqueness of both output limbs and
  all three division witnesses from the nine RC cells and reconstruction
  equalities. The unbounded 256-bit product itself never has to fit in
  the field. The sign and biased threshold predicates admit exactly the
  correct branch for zero versus arbitrary nonzero flag. The overflow
  theorem covers the asymmetry at ±2^127.
* `Helper.lean` reconstructs the three emitted helper layouts (485 words
  in total) and two partially optimized callers. `certify.py` checks
  exact emitted images by Lean kernel evaluation for every changed
  path and helper variant in that comparison. It applies the signed
  rectangle and magnitude theorems to the removed operations. For a
  partially optimized caller it proves the first product fits and
  checks the full caller against the reviewed template. No claim of
  safety is made for the retained checked suffix.
* `wide_vm.py` reuses the independent segmented machine and extends its
  arithmetic hints. `review.py` verifies declared parameter, return and
  implicit signatures, remaining checked operations and exact hint
  placement. `exercise.py` compares typed values, panic payloads, sign
  decisions and every RC cell to independent integer evaluation,
  including a second run with a large nonbinary truth value on selected
  inputs. Wrong high/low, sign, limit, quotient and remainder witnesses
  fail RC or immutable memory checks, including compensated edits.
* Replacing each removed multiplication with an addition changes a result.
  Four one-unit edits to threshold checks admit wrong branch choices at
  the signed edges. Suppressing the high-limb panic makes 2^64 × 2^64
  return zero. These are deliberate mutations of copies, with no change
  to the compiler.

The association between assembly templates and modeled equations, typed
entry assumptions, source oracle and independent machine remain reviewed
code. The arithmetic proofs do not establish the correctness of the
decoder or all VM transitions. Some retained failure code remains uncovered.

## Reproduction

From the challenge root with Python 3.14.6 and Lean 4.36.0, run

```sh
python3 rounds/wideproductcheck/review.py
python3 rounds/wideproductcheck/review.py --tail
```

Append `--rebuild` to each command for fresh A B B A capture with the
named clean checkouts, matching release CLIs and dependency libraries.
`programs.json` and `tail.json` retain all sources, Sierra, CASM, words,
hints, host metadata, executable pins and repeated hashes. Capture uses
the CLI and a separately linked assembly driver. Both captures and repeat
rebuilds ran on an Apple M4 Max with macOS 15.3.1 and rustc 1.97.1.
