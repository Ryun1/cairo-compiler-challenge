# Short debit assembly checks

## Before measurement

Compare the existing compiler at workspace/signed (50cf47d0d) with the
short debit candidate at workspace/shorter (959ac5e48). A one-limb bound
on a debit subtotal should replace a wider field borrow proof with one
u128 subtraction. Full-width subtotals may require several prefix checks
or reuse the existing field proof. A wrong branch, dropped operand or
misencoded failure is a rejection.

Use interleaved A B B A captures of whole standalone programs. Cover
mixed widths, repeated costs, 128-bit boundaries, overflows in a subtotal,
and failures at each debit. Independently check Sierra, assembly, hint
operands, scalar equations, range-check cells and the complete success
and panic frames. Preserve regressions. The scope excludes caller
recompilation, downstream application costs and proving time.

## Reproduce

From the challenge root run

```sh
python3 rounds/shortcheck/review.py
python3 rounds/shortcheck/review.py --rebuild
uvx --offline ruff check rounds/shortcheck
uvx --offline ruff format --check rounds/shortcheck
```

Python and Lean replay the committed images with scratch in
`workspace/shortcheckrun`. The rebuild additionally needs both release
trees and their libraries. It checks CLI and sidecar CASM equality and
repeats the interleaved captures. The complete Sierra, words, hint strings,
linkage, source hashes and host details are in `programs.json`.

## Results and tradeoffs

The captures at 50cf47d0d and 959ac5e48 used Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, Python 3.14.6 and Lean 4.36.0. The table shows standalone
word counts and closed interpreter counts. Each amount is one. Starting
with the exact amount due exercises success with a zero balance. Starting
with zero exercises immediate failure.

| Amounts, in debit order | Words A → B | Success instructions A → B | Success RC A → B | Immediate failure instructions A → B | Failure RC A → B |
| --- | ---: | ---: | ---: | ---: | ---: |
| u8, u8 from u8 | 70 → 41 | 12 → 10 | 2 → 1 | 21 → 20 | 1 → 1 |
| u128, u128 from u128 | 70 → 56 | 12 → 12 | 2 → 2 | 21 → 21 | 1 → 1 |
| Three u64 from u128 | 57 → 42 | 11 → 11 | 1 → 1 | 27 → 21 | 3 → 1 |
| u128, u16, u8 from u128 | 57 → 57 | 11 → 13 | 1 → 2 | 27 → 21 | 3 → 1 |
| u16, u128, u8 from u128 | 57 → 71 | 11 → 15 | 1 → 3 | 27 → 21 | 3 → 1 |
| Three u128 from u128 | 57 → 71 | 11 → 15 | 1 → 3 | 27 → 21 | 3 → 1 |
| Same u64 charged 256 times from u128 | 310 → 295 | 264 → 264 | 1 → 1 | 280 → 274 | 3 → 1 |

The three-prefix strategy trades a slower, larger success path for a
cheaper early failure. The position of a full-width amount matters.
The first probe predicted separate checks for all three amounts. In
two cases the existing local optimizer also combined adjacent narrow
amounts into a subtotal. The final oracle partitions the input into
ordered groups separated by full-width charges, checks the resulting
Sierra calls and verifies the exact assembly for each combination.
The emitted group count is 49 across 34 changed programs, 23 using
one borrow. Standalone words total 2,389 → 1,890.

## Checks and limits

* Lean proves that each constrained residue and RC cell forces the right
  borrow decision for arbitrary flag values. The prefix trace terminates at
  the first failed borrow with the exact RC sequence. Grouping nonnegative
  charges preserves the final mathematical balance or failure. When the
  subtotal fits one limb, every prefix of that subtotal is an exact field
  addition. The driver checks each typed bound and the complete charge order.
* Kernel evaluation compares all 1,890 changed words to instruction
  templates including AP padding, branch displacements, RC progression,
  argument positions, high limbs and the shared failure handler. The
  interpreter separately checks actual hints and the precise
  `u256_sub Overflow` failure data.
* All 1,324 changed instructions were reached in 4,150 before/after input
  pairs with 2,067 failures. Every one of the 343 possible first-failure
  positions was tested, including all 256 repeated debits. Three unchanged
  controls added 379 pairs. The controls cover a single charge, reuse of
  the opening operand and four full-width charges.
* On sampled cases, 1,029 opposite hint choices failed at a range-check
  write, and 843 alternate true-flag runs passed. The 151 edits include
  a counterexample at every borrow. Weakening the failure constant by one
  admits a false panic when all operands equal zero.
* The review depends on the independent closed interpreter, the typed
  fixture generator and the correspondence between the instruction
  templates and the borrow model. Earlier local review attempts exposed
  an import collision with the old recorder after automated import sorting.
  The driver now loads its own recorder before importing the original debit
  utilities. The complete rerun and rebuilt images use the paths above.
