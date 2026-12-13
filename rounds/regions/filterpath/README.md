# Path costs for conditional indexed traversals

Before measurement. Compare 15db272875cfcd5a05a7ca8dc07de38d5400ef10
in workspace/multitotal against workspace/filterpath. Investigate the
72 memory holes measured in the 96-item filter after advancing private
spans. A deferred address or unequal AP changes across the conditional
append may leave an empty stack slot along the rejected path. Preserve
the checked counter, early exits, branch semantics and observable
writes, and avoid changing metering, Sierra, corelib or the VM.

Compare interleaved release ABBA counters across empty and short calls,
multiple lengths and acceptance distributions, early success and first
failure, aliases, mixed-width items, value vs index writes, arrays and
other effects. Include previous applications, ordinary language and
core controls, classes and targeted negative cases. Verify the
preconditions and inspect the assembled programs. Keep adverse changes
and rejected hypotheses. Prefer deleting overhead in every iteration
while avoiding additional cost for zero and one item.

## Follow-up plan after pilots

The original 15db27287 pilot used AP balancing after u32 subtraction
on the bypass side of array append. Preserve both completed pilot
receipts. The checked terminal continuation can run directly after
its incoming arm, avoiding writes of merged gas, range check pointer
and array state. The first pilot still created an extra hole on ten
small or empty-output filters when the first iteration was specialized.
Apply the same terminal treatment at specialized entries. The second
pilot fixed these holes but both pilots grew the standalone filter
from 100 to 164 textual CASM lines because a specialized entry became
profitable relative to the larger recursive body. Investigate this
tradeoff against the integrated base bd1ebd09c6b0263c1c6f0c54b7697c450038b7fc
in a fresh workspace/guardedtail worktree. Reuse the existing compact
terminal copying and specialization budget on that revision. Repeat
all primary measurements there. Compare words as well as counters.

An initial 256-row direct literal with a second 256-element output
literal hit an offset overflow on 15db27287. Construct each 256-element
argument in its own helper in both arms. Keep the same inputs, lengths
and independent expected values in the measured fixtures.

## Compiler

Final comparison uses workspace/filterbase at bd1ebd09c6b0263c1c6f0c54b7697c450038b7fc
and workspace/guardedtail at 9591728244da188701ceb0ba8e7c64432c2610d2.
The one-patch local results/guardedtail.mbox replayed cleanly to
b307d711ddec1ba5675d57dc0fc170743fb8db93. Formatting, scoped Clippy
and all 104 release lowering tests passed. The added lowering snapshot
exercises a checked increment after both outcomes of an index filter.

The previous [cursor change](../advance/README.md) eliminated an
indexed read, but left a join before incrementing the index. The
compiler materialized the range-check pointer, gas and output array
on each branch. The shorter comparison path then advanced AP by one
with no corresponding write. A single iteration choosing this path
can leave a hole. In the 96-item example, 71 values missed the cutoff
and each added a hole.

The compiler now reuses the bounded [tail-copying pass](../../bytestream/README.md)
for a terminal check with two incoming jumps. It substitutes the
actual incoming operands for the formal join variables and allocates
fresh names for the local definitions. It preserves the existing
statements on the incoming edge, then runs the original check,
its failure path or the direct transfer. Neither the counter check
nor any earlier read, assertion, array update or withdrawal is
speculated. The guard and both exits must fit the existing cap of
eight statements and the recursive arguments fit ten cells. A
specialized entry with an already-folded guard is also eligible for
the small constant-and-pack case.

A specialization that transfers to the full dynamic loop on two or
more branches keeps both bodies live. Such entries now use the
compiler's smaller inlining budget. On the integrated base, the third
pilot produced 236 words for the index filter. The fourth cut this to
159. Handling a first step where the initial aggregate also folded
reduced the standalone conditional arithmetic program from 213 to
149 words. The larger entries saved several additional steps on
short inputs. The selected version retains the empty-input cost
and still saves at least two steps per nonempty item. The pilot
receipts in pilots/ are diagnostic records of intermediate builds,
including the ten initial hole increases. Only the final measurements
use the committed compiler revision.

## Measurements

Apple M4 Max, macOS 15.3.1, Rust 1.97.1. Local release VM counters
in ABBA order, with an A-only control and two identical comparisons
on the main fixtures, ordered effects and local order-book dispatcher.
The fixtures include constructing inputs and checking results. Each
dispatch includes serialization, library calls and storage.

| Case | Steps | Memory holes | Estimated gas |
|---|---:|---:|---:|
| Index filter, 25 of 96 accepted | 3,432 → 3,002 | 72 → 1 | 359,140 → 315,430 |
| Filter returned prices, 25 of 96 | 3,432 → 3,002 | 72 → 1 | 359,140 → 315,430 |
| Two-cell price records, 71 of 96 | 4,682 → 4,323 | 1 → 1 | 486,650 → 450,750 |
| Equality filter, 25 of 96 | 3,144 → 2,881 | 1 → 1 | 322,910 → 296,610 |
| Conditional rolling value, 25 of 96 | 2,660 → 2,326 | 143 → 1 | 280,830 → 246,010 |
| Conditional rolling value, 0 of 256 | 6,958 → 5,934 | 513 → 1 | 736,730 → 629,210 |
| Index filter, 256 of 256 | 13,389 → 12,621 | 1 → 1 | 1,392,700 → 1,315,900 |
| Index filter, 0 of 1 | 99 → 94 | 9 → 8 | 10,160 → 9,650 |
| Order book, 64 of 256 accepted | 25,240 → 24,088 | 198 → 6 | 2,868,840 → 2,751,720 |
| Order book, single accepted quote | 490 → 487 | 6 → 6 | 218,250 → 217,950 |
| Order book, single rejected quote | 425 → 420 | 7 → 6 | 211,270 → 210,760 |

All 180 nonempty filter and arithmetic calls reduced steps and gas.
All 20 empty calls were unchanged. Holes fell in 60. Seven of 13
ordered-effect tests and ten of 11 dispatcher calls also reduced
steps and gas. No measured counters increased in these suites. The
order book kept two selectors, its ABI, two library calls, two storage
reads and one write. Its bytecode grew from 735 to 756 words and
serialized Sierra from 479 to 482. The compiled hash changed.
Standalone programs grew by 20 to 25 words. This is a tradeoff
between runtime cost and deployment size. There are no wall-clock,
network-fee or proving-time claims here.

All four policy comparisons preserved counters and statement counts.
With optimizations disabled, both compilers hit the same offset
overflow on the full suite in all four arms. The 160 cases up to
length 32 ran successfully in that mode. Pair, Quad and skipped
folding ran all 200 cases.

The earlier 46 cursor tests improved on seven cases. Counters were
unchanged in 116 bytestream tests, 70 multi-total reductions, 146
language/application tests and all 738 active core tests. Three core
tests remained ignored. The seven reference classes preserved compiled
hash, ABI, selectors and sizes.

## Assurance

Tail.lean proves equivalence for a tree-shaped continuation with
arbitrary typed values, operations, ordered state, early failures,
multi-output assignments and two-way decisions. It permits aliased
live-ins. Each local definition must have a fresh name that no other
source variable maps to. Its environment is the join's simultaneous
substitution. The proof covers both retained checks and an already
folded first step.

lowering.py reads the actual LowerImplicits and PairLoopIterations
dumps. It checks the retained blocks and statement prefixes, parses
the incoming operands, preserves operation symbols, types, arm order
and destinations, and independently extracts the old and new tails.
For each of the 14 emitted or considered continuations from the
five standalone programs, the Lean kernel checks freshness and the
equality implied by the proof against the new term. negative.py
rejected all 33 corruptions of the step constant, transferred operands
or panic payload. The two compiler builds agreed on every input
to this pass.

Checks.lean checks the biased and unbiased subtraction constraints,
equality and the tick decision. The branch proof is independent of
the supplied hint flag. Encode.lean constructs the full candidate
instruction streams, including both checked exits, argument layout,
writes, fees, panic labels, branch destinations, hints and hint
positions. Lean 4.36.0 matched the signed words and hints for all
five programs, and rejected all 103 mutated examples. Rebuilding
the dumps and programs from source matched the retained receipt.

Costs.lean follows both successful routes to the recursive transfer
in each pair of signed word lists. All twenty routes returned to
the right entry with the expected number of steps, explicit unfilled
AP slots and range-check writes. Every mixture of complete admitted
iterations takes at least two fewer steps per item, with no explicit
padding on the new paths and the same number of checks. This excludes
entry, exit, gas failure and error paths. Using the actual acceptance
counts for each input, the route model predicted the full measured
changes in steps, gas, holes and builtin counts exactly on all 200
fixtures. On a skipped index, the model removes five steps and one
hole. On an appended index, it removes three steps.

The typed-input assumptions, dump parser and faithful lifting of
the reviewed instruction templates remain trusted. These checks
do not verify the general Rust matcher, complete VM semantics,
out-of-gas behavior or the deployed Starknet environment.

## Reproduction

Use the [release setup](../../fusion/README.md) with the two final
compiler checkouts at the exact revisions above. The review runs
against the committed receipts and Lean.

```sh
python3 rounds/regions/filterpath/review.py
for tree in filterbase guardedtail; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/filterpath/translation.py --rebuild
out=$(mktemp -d "$PWD/results/filterpath.XXXXXX")
for script in effects fixtures; do
    python3 rounds/regions/filterpath/$script.py "$out/control_$script.json" --baseline filterbase --candidate filterbase
done
for pass in one two; do
    for script in effects fixtures; do
        python3 rounds/regions/filterpath/$script.py "$out/${script}_$pass.json" --baseline filterbase --candidate guardedtail
    done
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline filterbase --candidate guardedtail --application
done
for script in regions/advance/applications regions/multitotal/fixtures bytestream/cases; do
    python3 rounds/$script.py "$out/${script##*/}.json" --baseline filterbase --candidate guardedtail
done
python3 rounds/regions/filterpath/policy.py "$out/policy.json"
python3 rounds/regions/filterpath/contract.py "$out/orderbook.json"
python3 rounds/flow/core.py "$out/core.json" --baseline filterbase --candidate guardedtail
python3 rounds/global/compile.py "$out/classes.json" --baseline filterbase --candidate guardedtail
```
