# Preserve both field widths and known zeros at an internal call

Before measuring, compare 9e38028fa587e0ca27f17c281028d4b4e1998f3a
to a separate compiler branch. Hypothesis: if two u64 prices are
converted to u256 and then multiplied, specializing zero high limbs
alone still leaves an expensive wide multiplication proof. Existing
unsigned upcast witnesses for the surviving arguments should be safe
to transport through the same product layout. Retain the ordinary
constant specialization if combining them would increase cost, change
the signature of a public entrypoint, mix unrelated layout assumptions
or require recursive re-entry. Try composed price/quantity, rescaling
and one-word product helpers with zero fields, nonzero field controls,
overflow controls, writes, typed representation and broad regression
checks. Replay Lean lemmas for the value and bound, and a same-build
control plus two ABBA comparisons using release counters. Use existing
Sierra operations and corelib only.

After the isolated mixed-specialization measurements, re-run the same
focused suite end to end against the original fbf9cda82 compiler. Use
the same release tool fingerprints as in the static baseline and two
additional ABBA blocks. This is an exploratory comparison across all
three commits to avoid adding percentages from separate experiments.

## Results and scope

Compiler `27aaeb132ccae23c08b6ce4db3dcca5d04576d08` replayed to tree
`5e1c08b821189a5c3aadb8b4e0a5e528e60b9ea2`. All 92 lowering and 13
compiler tests passed, including missing target capabilities, higher
limbs, mixed operand widths and restoration on the same database.
Formatting, scoped Clippy and patch replay passed.

A call can now keep the typed low field and literal zero sibling
together. The candidate must be a fresh acyclic specialization
using a single level of product fields, with exact argument types and
strictly smaller estimated code than the constant variant. The size
policy and existing target gates still apply. A tiny constructor body
of at most 16 statements eligible under the existing inline policy can
be rebuilt at its original location. This reveals that a subsequent
division may also use the single-word representation. No high limb is
dropped from the public signature.

Both pairs of release ABBA measurements agreed exactly. The A/A control
was stable. All measurements include test setup and assertions, using
one Rayon thread on an Apple M4 Max, 14 logical cores, macOS 15.3.1,
Rust 1.97.1 and Lean 4.36.0. Python supplied independent arithmetic
references. Gas is the runner estimate. These constructed programs do
not measure network fees, compilation speed or proving time.

| Workload | Comparison | VM steps | Range checks | Estimated gas | Memory holes |
| --- | --- | ---: | ---: | ---: | ---: |
| 96 quantities × prices, scale 10,000 and checked sum | Product change alone | 11,383 → 3,393 | 2,548 → 480 | 1,328,790 → 374,690 | 284 → 190 |
| Same line items | All three changes | 17,784 → 3,393 | 4,511 → 480 | 2,116,120 → 374,690 | 382 → 190 |
| Nine u64 pairs widened to u256 and multiplied | Product change alone | 443 → 110 | 81 → 0 | 57,070 → 10,900 | 73 → 1 |
| Same u64 products | All three changes | 1,028 → 110 | 261 → 0 | 129,070 → 10,900 | 82 → 1 |
| Nine products reduced modulo 2^128 | All three changes | 1,451 → 110 | 396 → 0 | 176,320 → 10,900 | 28 → 1 |

The isolated product change improved 9 of 49 cases with no counter
increases. The 59 language examples and 87 Starknet tests retained
identical counters. Across all three changes, 39 of 49 focused cases
used fewer steps and less estimated gas. The only increasing resource
was the extra 80 holes in 40 chained runtime divisions described in
`../runtime`. The full-width and overflow controls passed.

## Assurance

`Products.lean` proves reconstruction of a list of plain, constant-zero
and losslessly widened unsigned slots. It proves that two u64 values
multiply without overflowing a u128. For `scaled.cairo`, the compiler
preserves the public Sierra signature and replaces both guarantee
verifiers, the raw wide multiplication and wide division with bounded
operations. The new CASM is 12 instructions plus a hint.

The checker accepts exactly the emitted CASM instruction shape, including
register addresses, AP advances, the return tuple and RC progression.
It extracts the six scalar parameters and instantiates a Lean equivalence
between the field constraints on arbitrary hint outputs and Euclidean
division by 100. All 157 generated instruction mutations fail the
recognizer. The proof assumes valid u64 arguments, standard scalar field
and range-check semantics, fresh stack and RC space, and the Python
template's mapping of stack cells. The Rust compiler, interpreter and
Python decoder have not been verified. This is one compiled example.

## Replay

Use clean release trees `workspace/outputs`, `workspace/elisionrun/runtime`
and `workspace/elisionrun/products` at fbf9cda82, 9e38028fa and 27aaeb132.
From the challenge root use fresh output paths for new measurements.

```sh
p=rounds/elision/products
python3 "$p"/review_products.py --rebuild
python3 "$p"/bench_products.py workspace/cart-aa.json --baseline elisionrun/runtime --candidate elisionrun/runtime
for sample in first second; do
  python3 "$p"/bench_products.py workspace/cart-"$sample".json --baseline elisionrun/runtime --candidate elisionrun/products
  python3 "$p"/bench_products.py workspace/combined-"$sample".json --baseline outputs --candidate elisionrun/products
done
python3 rounds/language/examples.py workspace/cart-language.json --application --baseline elisionrun/runtime --candidate elisionrun/products
```
