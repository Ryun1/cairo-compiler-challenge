# Reconstructing two-term residuals

Before measurements. The compiler proposes to synthesize the final
result of an expression from two narrower values after cancellation,
instead of another checked operation on full-width intermediates.
Compare against 44d78803a on the same sources in A B B A order.
Retain successful and unsuccessful attempts. Validate control,
typed results, panic data and order of the two initial checks. Include
both signs and reversed terms, repeated inputs, nontrivial product
terms, conditional computation, a log observation between checks and
negative cases where the proposed reconstruction would be wrong or
too wide. Inspect both Sierra and concrete words. Aim for symbolic
trace checks of the synthesized expression, and measure static and
dynamic tradeoffs separately.

The initial linearmul-style log probe on the baseline returned
`*log.at(0)` after the residual. The compiler could defer allocation
and append until both checks succeeded, leaving no observation of
the first value when the second update failed. Read the logged
value before the second check to make this a stricter probe. Retain
the deferred case as a separate control on the actual write position.

## Result

The candidate at 7972960fe rewrote 44 standalone callers. They totaled
7,805 → 5,530 words. The original two checked results remain live in
both images. Only the third signed check disappeared. The 28 negative
controls kept identical Sierra, entries, CASM, words and hints. Those
include two unrelated bases, wide inputs, a selected base lacking a
common prefix, and a conditional second update.

| Example successful call | Words | Steps | RC |
|---|---:|---:|---:|
| i128 base plus i64 offsets, spread | 165 → 111 | 19 → 15 | 3 → 2 |
| Same with subtractive second update | 165 → 121 | 19 → 15 | 3 → 2 |
| i128 base plus two i64 products, spread | 167 → 113 | 21 → 17 | 3 → 2 |
| i64 base plus two i32 products, spread | 176 → 119 | 27 → 21 | 6 → 4 |
| i128 spread across a possible explicit panic | 185 → 131 | 20 → 16 | 3 → 2 |
| i128 spread across a logged value | 194 → 140 | 25 → 21 | 3 → 2 |

The sample uses the first applicable inputs of (12, −4, 9, −2, 7)
and a false selector where present. Steps include the return in the
independent interpreter. There were no slower calls in this corpus.
This does not measure VM wall time, gas or proof time.

## Checks and limits

* The gate checks exact typed entries, evidence of two retained checks
  plus the expected bounded operation, helper dispatch, hint expressions
  and RC increments. The symbolic Lean decoder handles both FP cursors
  and cursors carried through a join in AP-relative cells.
* Lean checked 796 symbolic paths across all widths, including both
  branches of each signed failure, the three possible interruption
  points in the explicit panic test and both selector values at joins.
  It checks input coefficients, returned values, RC expressions and
  cells, tested expressions, helper jumps and panic payloads. Each
  unchanged image was checked once. Price.lean covers the factor pairing
  and the typed ranges. A counterexample proves that subtracting the
  second product from the base would invalidate the subtraction proof.
  With zero base and all factors MIN, both updates succeed and the
  difference is exactly one above MAX. The compiler kept that check.
* Replay matched 38,664 inputs to changed programs. The first update
  failed 7,681 times, the second 4,254 times and an intervening explicit
  panic ran 1,496 times. Both log placements matched their baselines.
  Of 2,778 writes, 214 preceded a panic. The controls added 42,148
  pairs including 2,768 final failures. Of 3,488 candidate instructions
  in changed programs, 3,396 were reached. Remaining directions include
  index failures reading a one-element log. All 3,192 malformed witnesses
  and 88 corrupted branches failed an RC. Substituting the base for the
  residual changed 44 ordinary returns.
* The typed source correspondence, the Python association of paths and
  symbolic obligations, and the correspondence of the decoder and
  interpreter to VM semantics remain assumptions. This combines trace
  certificates and general arithmetic lemmas with finite execution tests.

Run `python3 rounds/residualcheck/check_residual.py` from the challenge
root. Append `--rebuild` to repeat the release A B B A capture with
`workspace/endpoint`, `workspace/residual` and their pinned dependencies.
The host used Apple M4 Max, macOS 15.3.1, Rust 1.97.1, Python 3.14.6,
Lean 4.36.0.
Both A B B A captures reproduced all programs and both directions of
both initial failures were exercised on every changed image.
