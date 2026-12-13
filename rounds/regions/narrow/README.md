# A single checked debit for narrow monetary amounts

Baseline d36b7f1c675b916090680f1ea2e6950113681a52 in workspace/debits.
Candidate workspace/narrowdebits. No changes to targets, corelib, the
judge or the source program. This is separate from the full u256
arithmetic path. An opaque u256 opening balance and several directly
widened unsigned debits should need a single checked u256 subtraction.
Start with u8 through u64 whose 256 charges fit a u128 in aggregate.
Test whether the same idea is worthwhile on u128 charges by explicitly
retaining their carry. Reject any costlier presentation.

Require a direct left spine, no escapes, canonical conversions and
checked wrapper, no intervening effects, correct lengths at limits and
an unchanged panic continuation. Check interleaved conversions as
well as precomputed ones. Compare strict release A/A and paired ABBA
counters, adverse controls and a caller with actual contract dispatch
and storage. Check the broad language, application, class and corelib
suites. Supply independent Lean arithmetic and emitted-code checks.

## Result

The final policy accepts at least two directly widened u8 through u64
charges. It computes their exact subtotal with bounded integer additions,
widens once, rebuilds the high-zero u256 and reuses the final subtraction
and its panic continuation. When at least one charge is u128, a single
field subtotal may need all three checks of the two-limb split. Keeping
both limbs makes the final subtraction exact even if the carry exceeds
one. The maximum cost is five range checks on success. Require at least
six original checks before choosing this path.

The initial three-charge u128 policy at
16845a650a57ecd6491667ed3e46e093e583d6f1 raised gas on all ten measured
three-charge cases plus the carry control. It also lost the existing
full-width optimization when a final widening followed three opaque
debits. The revision at 3d15495d797e3c0891c487eb854cbad7f0ee031b
fixes these cases by guarding the start of the region and requiring a
strict slow-path check saving. The compiler checks each widening's
exact core identity and actual lowered body before it may remove an
interleaved conversion. Custom operators, statement effects, extra uses
and literal arguments are covered by negative tests. The two commits
replayed from results/narrowdebits.mbox, SHA-256
e2e3d8a44d6c8b982ef17b117af683479540e2c539017e16695d5c99850264bc,
to tree 6f42d3129c90ca02029c6d5b5aaca028ef930067.

### Measured counters

Release measurements on Apple M4 Max, macOS 15.3.1, Rust 1.97.1 with
one Rayon thread. A/A controls and two independent interleaved A B B A
runs retained every counter. The new storage test accepts four mixed
u16, u32 and u64 charges per order, or six u128 payroll charges per
employee, debiting a u256 balance. All seven tests cover local library
dispatch, argument construction, storage and result checks.

| Workload | Steps | Range checks | Memory holes | Estimated gas |
|---|---:|---:|---:|---:|
| 64 orders | 10,783 → 8,863 | 1,046 → 854 | 649 → 393 | 1,530,230 → 1,322,230 |
| 64 orders crossing low zero | 10,773 → 8,855 | 1,046 → 854 | 648 → 393 | 1,529,220 → 1,321,430 |
| 64 payroll records | 13,281 → 11,041 | 1,046 → 854 | 777 → 713 | 1,804,990 → 1,566,910 |
| 64 payroll records with full carry | 13,665 → 11,617 | 1,046 → 982 | 393 → 393 | 1,839,550 → 1,636,670 |
| Four calls, 15 mixed narrow charges each | 590 → 198 | 60 → 4 | 97 → 37 | 73,500 → 24,380 |
| Four calls, 15 maximum low limbs each | 670 → 286 | 60 → 20 | 37 → 37 | 74,700 → 34,300 |

The contract retained its ABI, four external selectors, three library
calls, six reads and four writes. Its compiled hash changed. Bytecode
fell from 2,209 to 2,000 words and serialized Sierra from 964 to 899.
The empty batch was unchanged. Across 169 focused tests, 120 reduced
gas estimates and 106 reduced memory holes. Neither counter increased.
Steps improved on 99 tests and increased on 16 first-failure cases.
Range checks improved on 94 tests and increased on seven first failures.
A 257-charge stress case failed on the first debit in 34 → 300 steps.
No fee or elapsed-time claims follow from these estimates. All 99
release lowering tests passed, with formatting and scoped Clippy.
The 146 language and application tests and 738 active corelib tests
retained their counters. Three print tests remained ignored and all
seven pinned classes retained their compiled hash, ABI and selectors.
Fresh compilation reproduced every assembled proof receipt.

### Proof boundary

Narrow.lean proves typed and full-limb bounds, mathematical equivalence
to the sequential program, first failure preservation, and the two-limb
subtraction rule. It checks the range and field equations of the
hinted unsigned difference on both borrow branches. Encode.lean
separately encodes the reviewed typed and split templates. The checker
decodes the sum operands, verifies all signed words, hint positions and
hint text, and proves arithmetic equivalence for all well-typed inputs
of each of seven concrete assembled programs. It rejected all 49
deliberate operand, instruction, branch, return or hint mutations.
Three narrow charges shrank from 112 to 53 words. Fifteen u64 charges
shrank from 472 to 65 and fifteen u128 charges from 472 to 117.
The compiler matcher, general VM semantics, gas exhaustion and contract
execution are outside these mathematical proofs. The contract is
differentially tested locally. No end-to-end prover was run.

### Reproduction

Use the [release setup](../../fusion/README.md) and the named pinned
checkouts. The first command reviews receipts and reruns Lean 4.36.0.
The rebuild additionally requires the release tools and linked drivers.
```sh
python3 rounds/regions/narrow/review.py
for tree in debits narrowdebits; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
done
python3 rounds/regions/narrow/translation.py --rebuild
out=$(mktemp -d "$PWD/results/narrow.XXXXXX")
for script in fixtures adverse; do
    python3 rounds/regions/narrow/$script.py "$out/${script}_control.json" --baseline debits --candidate debits
    for pass in one two; do
        python3 rounds/regions/narrow/$script.py "$out/${script}_${pass}.json" --baseline debits --candidate narrowdebits
    done
done
for pass in one two; do
    python3 rounds/language/examples.py "$out/language_${pass}.json" --baseline debits --candidate narrowdebits --application
done
python3 rounds/regions/narrow/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline debits --candidate narrowdebits
python3 rounds/global/compile.py "$out/classes.json" --baseline debits --candidate narrowdebits
python3 rounds/regions/narrow/translation.py "$out/translation.json"
```
