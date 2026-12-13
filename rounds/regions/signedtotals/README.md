# Signed totals and weighted sums with checked induction bounds

Before measurement, compare c06331688d5c1b677c9b4969c330dbb34461ab03
in workspace/signedbase against a new workspace/signedtotals branch.
Target signed adjustments, changes and weighted reductions. Use the
existing checked induction counter and prior bounded product analysis
to prove both endpoints of every signed prefix including the charge
before the last failing increment. Permit a private field accumulator
and one checked signed projection when those bounds fit. Keep order of
reads, checks, partial updates and all earlier failures. Reject a bound
based only on cancellation, arbitrary signs, nonzero initial values,
repeated ticks and large products that exceed the headroom.

Keep the original Cairo and Sierra representations visible at the
boundary. No judge, corelib, network, gas model or VM changes.
Measure interleaved release ABBA on signed applications, controls,
core, classes, shared language tests and selected previous rounds.
Check negative, zero, one and maximum values, both signs of extrema,
short inputs, first failure ordering and broken recurrence. Test
machine-checked mathematical obligations, assembled words and hint
text and retain adverse measurements. Separate resource counts from
unmeasured fee, prover and wall-time effects.

## Result

The compiler commit is a31b108a090c4be0e3d923d394f659e15fb7d200,
on perf/signed-totals. The local results/signedtotals.mbox replayed
to tree 777639fe14d489cbf514f1c60a340413e4cd166e. Formatting,
scoped Clippy and all 104 release lowering tests passed. Snapshot
tests distinguish a proved i32 addition into i64 from the unsafe
subtraction of the same term.

At most 2³² charges can occur on a u32 induction variable. The most
negative possible i32 addition yields −2⁶³, which fits i64 exactly.
Subtracting the same charges could reach +2⁶³, one above i64::MAX.
The compiler keeps that check. It accepts a signed i64 × i32 product
into i128, using the canonical bounded type produced by the existing
signed product pass, and retains the checks on arbitrary i64 × i64
products. The proof includes shorter prefixes and the update just
before a failing counter increment. No cancellation between input
terms is presumed.

Apple M4 Max, macOS 15.3.1, release VM counters in ABBA order,
repeated on the fixture, ordered-effects, dispatcher and application
suites. Fixtures include argument construction and result assertions.
The local contract also includes dispatch, calldata and storage.

| Case | Steps | Range checks | Gas |
|---|---:|---:|---:|
| 256 i32 changes, i64 total | 6,155 → 4,630 | 767 → 259 | 669,090 → 481,030 |
| 256 i16 × i16 adjustments | 8,199 → 6,674 | 767 → 259 | 873,490 → 685,430 |
| 256 i64 × i32 net | 7,668 → 6,651 | 512 → 258 | 802,540 → 683,060 |
| 256 i64 × i32 debits | 7,677 → 6,656 | 513 → 258 | 803,510 → 683,560 |
| Failing final increment | 153 → 123 | 16 → 6 | 17,590 → 13,890 |
| Application error before counter failure | 158 → 128 | 16 → 6 | 18,190 → 14,490 |
| Ordered writes to an audit array | 478 → 441 | 32 → 20 | 49,940 → 45,400 |
| Ledger, 256 signed adjustments | 21,632 → 20,107 | 2,833 → 2,325 | 2,649,440 → 2,461,380 |
| Ledger, 96 price and quantity pairs | 12,936 → 12,559 | 1,363 → 1,269 | 1,676,940 → 1,632,660 |
| Ledger, single adjustment | 467 → 472 | 28 → 30 | 336,590 → 337,230 |

Across 119 fixtures and eight ordered-effects tests, steps and gas
decreased in 70 and increased in ten. Range checks fell in 60 and
rose in ten. Increases affected empty or one-item calls and cost at
most 640 gas, five steps and two range checks. Memory holes stayed
unchanged. The ledger kept its four selectors, ABI, three library
calls, four reads, three writes and 39 memory holes. Bytecode fell
from 1,721 to 1,702 words and serialized Sierra from 861 to 848.
The compiled hash changed. Four of its six tests improved. Empty
input was unchanged. These numbers do not measure proving time,
wall time or network fees.

Pair, Quad and skipped-folding modes preserved all counters on the
119 cases. The disabled mode could not materialize the 256-item i64
literals. Both compilers failed with the same offset overflow in all
four arms. That receipt is retained in policy.json. The remaining
106 cases ran with unchanged disabled-mode counters.

All 287 previous signed-product, 101 unsigned reduction, 46 cursor,
146 language/application and 738 active core tests had identical
counters. Three upstream tests remained ignored. All seven pinned
classes retained their size, compiled hash, selectors and ABI.

## Assurance

Totals.lean establishes a signed interval for every reachable prefix
from zero and proves agreement for addition, subtraction, observed
application errors and the first failing tick. The existing signed
product theorem checks all four corners. Projection.lean checks the
signed field projection under arbitrary hint flags and witnesses,
including the distinct split coefficient for i128. Encode.lean
constructs the entire candidate bytecode independently, including
specialized first calls, a direct recursive entry, source-order
reads, exit checks, gas constants, branches and hints. Lean 4.36.0
matched every signed word, hint location and hint string on all ten
optimized programs and rejected 106 corruptions. Each lost 12 words.
The three excluded programs retained exactly the baseline assembly.
Rebuilding all 13 from source matched the retained receipts.

This assurance assumes the typed input intervals, a faithful lift
of the templates and sufficient resources. Rust's SSA matcher, a
complete semantics for arbitrary CASM programs, gas exhaustion and
the Starknet execution environment are outside this proof.

## Reproduction

Use the [release setup](../../fusion/README.md) and exact revisions
above. The review uses retained receipts and Lean.

```sh
python3 rounds/regions/signedtotals/review.py
for tree in signedbase signedtotals; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/signedtotals/translation.py --rebuild
out=$(mktemp -d "$PWD/results/signedtotals.XXXXXX")
for script in effects fixtures; do
    python3 rounds/regions/signedtotals/$script.py "$out/control_$script.json" --baseline signedbase --candidate signedbase
done
for pass in one two; do
    for script in signedtotals/fixtures signedtotals/effects indexsum/fixtures advance/applications; do
        python3 rounds/regions/$script.py "$out/${script%/*}_${script##*/}_$pass.json" --baseline signedbase --candidate signedtotals
    done
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline signedbase --candidate signedtotals --application
done
python3 rounds/regions/signedtotals/policy.py "$out/policy.json"
python3 rounds/regions/signedtotals/contract.py "$out/ledger.json"
python3 rounds/signedmul/fixtures.py "$out/products.json" --baseline signedbase --candidate signedtotals
python3 rounds/flow/core.py "$out/core.json" --baseline signedbase --candidate signedtotals
python3 rounds/global/compile.py "$out/classes.json" --baseline signedbase --candidate signedtotals
```
