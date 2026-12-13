# Joint constraints across division trees

In the previous CASM experiment a single backward demand shares a check
with the adjacent division. It loses evidence when two disjoint chains
interleave or both outputs of the same split feed more splits. Before
measuring, compare fbf9cda82's opt-in compiler to a forest planner on the
same Sierra. Preserve the canonical compiler. Expect an additional saved
instruction and raw range check per new eligible edge. No change to the
AP delta, Sierra tariff, hint outputs, interfaces or ordinary compiler.
The number and offsets of range check accesses and hashes may change.

Starting from typed roots, reason backward through a straight-line region.
A subtree with quotient demand k proves its dividend below 2^128 * k * d
and its remainder below d. Each demand is at most 2^122. Its own raw
remainder check is unnecessary if *any* admissible child constrains it,
since the retained shifted remainder cannot wrap. Both limbs can be
constrained by children. Do not use the type of an unchecked intermediate
as evidence. Require actual dependencies and range-check pointer continuity.
Retain barriers at branches, new entries, unknown operations and aliases
that cannot be resolved. Include malformed graphs and cap boundaries.
Check the full tree rule in Lean, test generated words independently,
and run focused, broad and control comparisons in ABBA release order.
Preserve both successful and adverse results. Network changes and proving
time are outside the measurement.

## Results

Compiler `8a3d3542e77f4285082b9654437d4a82cf1b1b87` on perf/division-forest.
A replay of results/forest.mbox reproduced the tree. All 30 release
backend tests, formatting and scoped Clippy passed. The benchmark-only
[adapter](../chains/consumer.patch) was applied to both trees, giving
747151948 (singlepath) and 27dcf9c80 (multipath). The new policy changes
the existing opt-in backend only. Its compiled hashes differ, and the
original Sierra tariff is still charged.

On an Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1 and
one Rayon thread, the ABBA control held and the two ABBA comparisons for
each of the focused, language and signature suites matched. Range checks
and steps fell together. Tested gas, memory holes and other counters were
unchanged.

| Example | Steps A → B | Range checks A → B |
| --- | ---: | ---: |
| Decimal decomposition, 32 inputs | 1,312 → 1,280 | 256 → 224 |
| Interleaved decompositions, 32 inputs | 1,546 → 1,482 | 384 → 320 |
| Quotient cut at the product cap | 1,281 → 1,249 | 288 → 256 |
| Full SHA-256 account validation test | 1,481,790 → 1,472,741 | 179,695 → 170,646 |
| Full BLAKE2s account validation test | 375,662 → 375,484 | 58,304 → 58,126 |

The straight chain and branch controls were flat. All 59 language cases,
87 Starknet tests and 738 active core tests were unchanged from the
single-path backend. The account classes lost five and four CASM words
respectively. The five other class records were unchanged. These are
runner metrics, not end-to-end proof throughput or network gas savings.

## Assurance boundary

[Forest.lean](Forest.lean) proves equivalence for arbitrary assignments
of all four witness cells at each site. It derives the subtree bound
without assuming that intermediate outputs are typed. For a connected
tree of n divisions and no cap cuts, 2n+1 range checks suffice, compared
with 3n for the conventional layout. Cuts start new trees.

[Encoded.lean](Encoded.lean) proves the shortened root template and
checks its two emitted child sites, references, types, output cells,
AP changes, hint destinations, PC continuity and range-check pointer.
The [contract](codec.cairo) used identical serialized Sierra in four
builds. The actual three-site bytecode occupied 23 words on singlepath
and 22 on multipath. The checker rejected 258 root word mutations and
three metadata changes. The trusted boundary includes the extractor,
faithful representation of Sierra values, fresh builtin cells and the
mapping from the general planner to the selected proof tree. The Lean
result does not verify the Rust compiler, all class instructions or
the parser that produced the certificates.

## Reproduction

Use the [previous setup](../chains/README.md), with outputs and forest
as the compiler trees and identical consumer.patch on fresh detached
singlepath and multipath worktrees. Use a new output directory.

```sh
python3 rounds/forest/review.py
python3 rounds/forest/check.py --rebuild
out=$(mktemp -d "$PWD/results/forest.XXXXXX")
for tree in singlepath multipath; do
    for tool in classes signature; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$tool $tool.rs
    done
done
for pair in control:singlepath fixtures:multipath repeat:multipath; do
    python3 rounds/forest/fixtures.py "$out/${pair%:*}.json" --baseline singlepath --candidate "${pair#*:}"
done
for p in one two; do
    python3 rounds/language/examples.py "$out/$p.json" --baseline singlepath --candidate multipath --application
done
for p in first second; do
    python3 rounds/flow/signature.py "$out/$p.json" --baseline singlepath --candidate multipath
done
python3 rounds/global/compile.py "$out/classes.json" --baseline singlepath --candidate multipath
python3 rounds/flow/core.py "$out/core.json" --baseline singlepath --candidate multipath
```
