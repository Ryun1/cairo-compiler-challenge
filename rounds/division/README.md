# Verifying division and remainder in emitted contract bytecode

Before collecting site data, use compiler c0aa387ee on the same seven
classes as the validation round. The earlier inventory shows 341 bounded
division invocations. Expect the constant-divisor cases to emit the same
six instructions with three range checks and one divmod hint. Classify
other shapes explicitly. Check every supported statement against its
Sierra input and output intervals, resolved input cells, bytecode,
reference offsets, builtin pointer movement and hint operands. Treat
witnesses as arbitrary in the proof. Test altered witnesses, instruction
words, ranges and reference locations. Repeat builds and cross-check
compiled hashes. Keep the compiler and judge fixed for this measurement.

## Shared checks hypothesis

After observing the six-instruction form and proving single-guard
counterexamples, look for a second division of the first quotient or
remainder, in the same straight-line segment with no intervening
instructions. Require the same range-check pointer and a direct reference
to the first result cell. Expect at most one redundant range check per
link. Require a separate bound on the product of the divisors when
relaxing the quotient check. Do not count overlapping links twice. Keep
the measured compiler unchanged while testing the proof. Report static
opportunities separately from any measured resource benefits.

## Isolated VM experiment

After checking the chains, generate straight-line kernels with the exact
divisors and routing of the 53 linked groups. For each vector initialize
one input next to a single range-check builtin. Preserve every quotient,
remainder, shifted remainder and product in its existing stack cell.
Move the missing AP increment to the product store and compact subsequent
builtin offsets. Use ordinary Cairo VM instructions and DivMod hints.
Validate the emitted shapes in Lean and compare the actual VM resources
under same-build and repeated A B B A runs. Expect one step, one word
and one range check saved per link. Check edge values and generated
inputs independently. Exclude headers of real contracts, gas, protocol
admission and prover execution. No compiler tariff or ABI changes.

## Findings

The [class receipt](receipt.json) matches the [previous seven compiled
hashes](../validation/README.md) on c0aa387ee. Fresh builds in forward
and reverse order agreed. Of the 341 bounded divisions, 167 were in
SHA-256 and 174 in BLAKE2s. The other five classes had none. There were
203 standalone divisions, 21 pairs and 32 triples. Of the 85 links, 18
passed the quotient to the next division and 67 passed the remainder.

[Division.lean](Division.lean) proves the constraint relation for arbitrary
witnesses and exhibits counterexamples for missing guards. Lean checks
the actual instruction words, operands and types. The checker rejected
402 mutations of one site, the opposite routing on each link and an
unsafe product bound. [Chains.lean](Chains.lean) proves that a successor
can constrain the limb it receives when the suffix products are small
enough to exclude field wrap. The argument goes backwards from the
terminal division so it need not assume the omitted bounds. A chain of
n divisions uses 2n+1 range checks instead of 3n. All 53 groups met the
required bound. [Kernels.lean](Kernels.lean) relates both shortened
instruction patterns and the final full division to this relation.

### Isolated VM comparison

The [experiment](experiment.json) uses an Apple M4 Max on macOS 15.3.1,
Rust 1.97.1 and Lean 4.36.0. The four baseline control runs agreed, as
did two A B B A comparisons and a fresh replay. Each arm tested 32 inputs
for each of the 53 groups, checking the four intermediate cells per
division against Python integer arithmetic. Counts below cover one input
per group, including a load and return for each kernel. Code size sums
the 53 sequences once. The VM reported zero memory holes in both arms.

| Metric | A | B | B | A | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Range checks | 414 | 329 | 329 | 414 | 20.5% |
| Steps | 934 | 849 | 849 | 934 | 9.1% |
| Words | 1,263 | 1,178 | 1,178 | 1,263 | 6.7% |

The compiler remains unchanged. These are rebased arithmetic sequences
with the actual divisors and operand routes. Their dynamic frequency in
account validation is unknown. The 85 static savings out of 1,023 checks
at bounded division sites cannot be extrapolated to accounts. The proof
assumes fresh range-check cells, typed input, the instruction semantics
and the extraction and linking logic. Whole-program control flow, pointer
relocation, costs and compiler integration remain open.

### Replay

Use the [radix workspace](../radix/README.md) with the corresponding
release artifacts and pinned Jezero sources. Run from the challenge root
with Python 3.10 or later. Omit --rebuild to check the saved extraction.

```sh
python3 rounds/division/review.py --rebuild
python3 rounds/division/kernels.py
rustfmt --edition 2024 --check rounds/division/*.rs
python3 -m unittest discover -s tests
python3 -m unittest discover -s rounds/validation
```
