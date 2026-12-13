# Reuse an indexed read as its own bounds test

Prior to measuring, compare d83ac0f5c (workspace/enumjoin) against a new
compiler pass that recognizes the idiom i < s.len() immediately followed by
s.at(i) or s.get(i). Replace the unsigned subtract-and-branch and checked
array read with just the checked read. Its None continuation must be the
original out-of-bounds arm, including when that arm panics. Retain the
original read result on success. Require identical immutable array snapshot
and SSA index, matching order, no intervening work, discarded arithmetic
outputs and no unrelated predecessor. Typed, valid arrays have u32 lengths.
The failure continuation of the inner get is unreachable on the guarded
path. No changes to the core library, array representation, VM or tariff.

Expect one less range check per in-bounds array access and faster indexed
loops. Watch the out-of-range path for extra cost with multi-cell elements.
Test zero, one, several, the upper boundary and failure outputs, wrong
indices and arrays, state changes, different element sizes and live results.
Compare the independent general examples, Starknet and corelib on release
builds in ABBA order. Measure class sizes and retain negative results.

## Result

Candidate `674e76b401ae3aafb5fa064624e951f6ff86075e` on perf/index-guards.
The export in results/indexguards.mbox replayed to the same tree. All 90
release lowering tests, formatting and scoped Clippy passed. The first
test setup needed block reorganization before CSE and the generated
negative control needed the box and snapshot both dereferenced. The final
snapshots show the fused read and unchanged mismatched index and span.

Apple M4 Max, macOS 15.3.1, 14 logical cores, Rust 1.97.1, one Rayon
thread. The focused A/A control agreed and two interleaved A B B A
comparisons agreed for both suites. On the 96-element indexed traversal,
steps went from 3,103 to 2,527, range checks from 384 to 288, estimated gas
from 337,080 to 272,760. Nonempty 8, 32 and 96 element cases all saved
six steps and one range check per element. The empty loop also saved two
steps. Other language examples and the 87 Starknet and 738 active core
tests were unchanged, as were seven class records. No fee or prover claim.

Among 34 focused cases, all 12 successful basic reads saved seven or eight
steps. A test of ordered effects saved six. All 16 basic misses, including
empty arrays and u32::MAX, took **one extra step**, with 10 or 11 fewer
holes and 1,450 or 1,550 lower estimated gas. The required-field panic
saved gas and holes at equal steps. Four negative controls were unchanged.
These numbers include setup and assertions.

[Index.lean](Index.lean) checks the source-level equivalence, including
arbitrary success and failure observers, and the no-wrap condition for
a u32 subtract underflow. This assumes a faithful length and get, dead
subtraction results, an immutable snapshot and correct recognition of the
typed graph. It does not verify the Rust matcher or CASM memory semantics.

## Reproduction

Build enumjoin and indexguards with the [language setup](../language/README.md)
and link both classes drivers via rounds/flow/link.py. Run the retained
review or generate fresh receipts outside the tracked directory.

```sh
python3 rounds/indexing/review.py
out=$(mktemp -d "$PWD/results/indexing.XXXXXX")
for pair in aa:enumjoin edges:indexguards repeat:indexguards; do
    python3 rounds/indexing/edges.py "$out/${pair%:*}.json" --baseline enumjoin --candidate "${pair#*:}"
done
for run in one two; do
    python3 rounds/language/examples.py "$out/$run.json" --baseline enumjoin --candidate indexguards --application
done
python3 rounds/flow/core.py "$out/core.json" --baseline enumjoin --candidate indexguards
python3 rounds/global/compile.py "$out/classes.json" --baseline enumjoin --candidate indexguards
```
