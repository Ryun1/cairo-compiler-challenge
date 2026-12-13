# Cancellation of product terms

## Before comparison

Compare relation (3bbc7bd24) with the subsequent linearmul revision in
A B B A order. Reuse the six-output half-width product callers from
relationcheck, then isolate multiplication in all four widening pairs.
Exercise exact, reversed and swapped factors, repeated operands, sibling
products, different factors and joins. Include an independent checked dot
sum that reaches exactly 2^(k−1) and a prefix sum that must fail even if
the final algebraic result fits. Check cancellation across an observable
log write. Keep fully wide inputs where even the first multiplication
may panic. Inspect Sierra and emitted words, preserve adverse or unchanged
results and distinguish template or finite evidence from general proofs.

## Actual comparison

The candidate was 27cd1388f. All four widening pairs changed on exact,
swapped, repeated, reversed, outer, prefix and logged cases. The five
remaining families, including joins and fully wide operands, were byte
identical. Together the 28 changed standalone programs went from 3,334
to 1,988 words. The formerly missed i128 six-output case changed as
well. Its original wide entry remained intact.

| Input (7, 5, −13, 17) | Words | Instructions | RC |
|---|---:|---:|---:|
| i32 → i64 exact, with final dot sum | 114 → 70 | 24 → 17 | 4 → 2 |
| i64 → i128 exact, with final dot sum | 108 → 66 | 20 → 14 | 2 → 1 |
| i64 → i128 first checked sum, then restoration | 157 → 106 | 23 → 18 | 3 → 2 |
| i64 → i128 restore across a logged difference | 95 → 40 | 20 → 14 | 1 → 0 |
| i64 → i128 six-output wrapper | 1,065 → 1,031 | 39 → 33 | 2 → 1 |
| Same program, original i128 helper | 1,065 → 1,031 | 642 → 642 | 141 → 141 |
| Full i128 inputs, checked factor controls | 306 → 306 | 177 → 177 | 38 → 38 |

Steps are independent interpreter counts at a single typed call,
including the return. Words cover the standalone image. The i32 and
i64 six-output programs stayed identical to the prior comparison.

## Additional proof and missed work

The first replay expected the final sum in the prefix case to fail
independently. That expectation was wrong. Lean's `Monomial.top` proves
that MIN × MIN is the only way a half-width product can reach its
positive maximum. The sum x*y+u*v reaches the positive overflow endpoint
only if all four inputs are MIN. The same holds for x*u+y*v. Hence
`Monomial.paired` proves a successful first sum suffices to establish
the second fits. The original first failure must still be preserved.
An independently computed final value also needs a valid Sierra type.

A mutation replacing each of the changed paths' scalar multiplications
by addition on the sample input changed 80 outputs or logs and another
four RC traces. In 41 cases the edit had no observable effect on the
sample. For example the i128 exact case still computes u*v. Below i128
the same case computes that term twice. These are candidate dead-code
eliminations requiring a liveness check. A silent edit on one input is
insufficient justification for deletion.

## Assurance

* `Products.lean` instantiates the symbolic evaluator from relationcheck
  with separate coefficients for seven unordered monomials. It checks
  both factor directions, including a repeated factor. Unsupported
  products fail closed. The scalar equations map to field arithmetic
  and signed rectangle bounds. The generated certificates check the
  ordered source expressions and cancellation identities.
* Across 324 symbolic paths, the evaluator verifies each observed
  control trace including jump and call offsets, the tested expression,
  RC cursor and cells, every success or failure slot and any live log.
  It tests both flag directions on retained checks even when their RC
  obligations would make that path impossible for legal inputs.
  Distinct identical controls are checked once. Wide operands and
  six-result callers use concrete checks outside this symbolic proof.
* Concrete replay matched 37,352 changed pairs (48 panics, 5,336
  writes), 32,016 unchanged pairs (3,600 panics) and 4,080 six-result
  pairs (1,608 panics). All 2,164 malformed arithmetic witnesses
  failed a memory or range constraint. Candidate coverage was 907
  of 1,331 instructions on changed cases and 1,314 of 1,666 on controls.
  Signed upper/lower limits make many branch directions infeasible.
* Input typing, source association, hint parsing and correspondence
  of the symbolic decoder to VM execution remain assumptions. These
  are scoped translation checks. They do not establish whole-compiler
  correctness or a proof-time speedup.

From the challenge root run `python3 rounds/linearmulcheck/check_products.py`.
Append `--rebuild` for fresh A B B A capture on the pinned worktrees with
their release libraries. Both captures matched on Apple M4 Max,
macOS 15.3.1, rustc 1.97.1, Python 3.14.6 and Lean 4.36.0. All sources,
words, hints, Sierra, CASM and entry metadata are retained in images.json.
