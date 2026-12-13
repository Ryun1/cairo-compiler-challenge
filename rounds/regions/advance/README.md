# Advance single-use spans through checked indexed loops

Before measurement. Use workspace/indexsum at
48413c59a55bf31f09b399913b4ed79e47d8f06f as baseline. Target the
existing indexed traversal, quantity and price totals and other
non-cryptographic checked loops. Reuse an advancing immutable snapshot
in place of an indexed load if the initial checked unsigned index
is zero, its sole back edge increments by exactly one, the length
and access refer to the same span, and no other use can observe the
changed cursor. Keep the checked counter and the actual index seen by
other code. Preserve panic and partial effect order including an early
second-array failure, the final counter increment and short inputs.

Treat array lengths as valid Cairo span lengths for typed successful
executions. The preceding accumulation proof must keep its independent
bound even if an array exceeds the counter range. Reject reset, skip,
nonzero index, wrong-snapshot and additional span use cases. Check
Lean obligations and exact assembly where applicable. Compare release
ABBA across focused, application, language, class and core tests with
adverse controls. Preserve all negative results. Do not change Sierra
semantics, metering, the VM or the judge.

## Compiler and assurance

Candidate 46e53d7d3bebb5664cd3e7fa0b8b252692f75cc9 on
perf/indexed-cursor passed formatting, scoped Clippy and all 100 release
lowering tests. The local results/advance.mbox replayed cleanly to tree
166af4dda399c6e49fc615ef88015fe2906a12ff on the pinned control.

The post-baseline hook runs before the caller inlines the specialized
first step. The unique external parent must pass zero and the sole
recursive call must increment this exact index by a checked one.
For each eligible cursor the only uses of the span are the single
read and forwarding that same span on the back edge. A successful
read must dominate the recurrence. The backend must allow snapshot
pop and struct construction. The compiler forwards the advanced span
without changing the successful item, the checked counter, failure
branches or the other arguments. In a paired traversal the second
array has its own read in the original order. The two arrays may
have different lengths, element types or a common underlying snapshot.
No new static array-length limit is assumed.

Advance.lean proves equivalence for every finite trace length, arbitrary
stateful continuation, changing counter, missing head, failing increment,
first-step specialization and positive element stride. It gives concrete
counterexamples to skipping the index and observer checks. Encode.lean
assembles all ten candidate programs independently of the compiler,
including complete words, branch offsets, embedded gas constants, hint
locations and hint text. The previous nine accumulation bound proofs
still apply. The tenth, a u64 by u64 product, must retain its checked
u128 addition. A new arithmetic theorem shows that its range checks
force the correct branch under arbitrary hint flags. Lean 4.36.0
rejected 103 deliberate mutations and the full rebuild matched.

The proof assumes valid typed spans, valid addresses, a faithful lift
of the reviewed instruction templates and sufficient gas. The Rust
matcher, the mapping of all CASM semantics into the model, gas exhaustion
and end-to-end proving are outside its scope.

## Release measurements

Apple M4 Max, macOS 15.3.1. Interleaved ABBA release VM counters,
repeated on the focused, dispatch and application suites. The baseline
includes [indexed reduction promotion](../indexsum/README.md), so only
the cursor change is measured here. These are local tests including
their assertions, fixture construction and dispatcher work where used.

| Case | Steps | Range checks | Gas |
|---|---:|---:|---:|
| Shared 96-item sum | 2,151 → 1,769 | 195 → 99 | 228,650 → 183,730 |
| 96 u64 prices × u32 counts | 3,302 → 2,540 | 289 → 98 | 350,330 → 260,760 |
| 96 full u64 × u64 products | 3,585 → 2,823 | 383 → 192 | 385,210 → 295,640 |
| Evaluate 96-term polynomial | 2,344 → 1,962 | 193 → 97 | 247,810 → 202,890 |
| 96 three-cell records | 3,010 → 2,532 | 193 → 97 | 314,410 → 259,890 |
| Compare two 96-item arrays | 4,475 → 3,716 | 288 → 97 | 579,496 → 490,226 |
| Filter 96 records by value | 3,741 → 3,432 | 315 → 219 | 396,050 → 359,140 |
| Cart, 256 prices | 19,597 → 18,575 | 1,814 → 1,558 | 2,374,620 → 2,254,500 |
| Cart, 96 prices and quantities | 12,446 → 11,684 | 1,268 → 1,077 | 1,621,300 → 1,531,730 |
| Early u64 addition overflow | 59 → 60 | 2 → 2 | 7,110 → 7,410 |
| One-element search | 62 → 65 | 3 → 2 | 6,310 → 6,560 |

Across 157 focused cases, gas decreased on 122 and increased on seven
empty, one-item or early-failing calls, by at most 300. Steps decreased
on 120 and rose on seven. Range checks decreased on 124 and never rose.
Memory holes increased on nine. In particular filtering 96 items used
72 holes instead of one, and searching used three instead of one.
Pair and Quad each improved six of the 46 new cases. Disabled and
skipped folding preserved all counters and statement counts.

Five of the six cart cases improved. The empty cart was unchanged.
ABI, selectors, three library calls, four storage reads, three writes and
40 memory holes were unchanged. Cart bytecode fell from 1,716 to 1,701
words, serialized Sierra from 852 to 841. The compiled hash changed.
Standalone bytecode shrank by five words per advancing cursor.
No network fees, wall time or end-to-end prover speed are inferred.

Among the 738 active core tests and 146 language and application cases,
only the shared indexed sum at lengths 8, 32 and 96 changed. All three
improved. The three upstream ignored tests stayed ignored. Five of
seven pinned classes had unchanged compiled hashes, size, ABI
and selectors. The two SHRiNCS account classes each lost nine bytecode
words, changing their compiled hashes while retaining ABI and selectors.
Their 37 Jezero tests passed with no counter increases. Validation
saved only 12 steps and three range checks on each. Both test programs
grew by two Sierra statements.

## Reproduction

Use the [release setup](../../fusion/README.md), the exact revisions
above and Lean 4.36.0. The retained receipts suffice for the review.

```sh
python3 rounds/regions/advance/review.py
for tree in indexsum advance; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-signature signature.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/advance/translation.py --rebuild
out=$(mktemp -d "$PWD/results/advance.XXXXXX")
python3 rounds/regions/advance/applications.py "$out/control.json" --baseline indexsum --candidate indexsum
for pass in one two; do
    for script in advance/applications indexsum/fixtures indexsum/edges; do
        python3 rounds/regions/$script.py "$out/${script##*/}_$pass.json" --baseline indexsum --candidate advance
    done
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline indexsum --candidate advance --application
done
python3 rounds/regions/advance/policy.py "$out/policy.json"
python3 rounds/regions/advance/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline indexsum --candidate advance
python3 rounds/flow/signature.py "$out/signatures.json" --baseline indexsum --candidate advance
python3 rounds/global/compile.py "$out/classes.json" --baseline indexsum --candidate advance
```
