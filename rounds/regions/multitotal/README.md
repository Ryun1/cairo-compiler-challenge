# Independent representations for multiple totals in a private loop

Before measurement. Compare a31b108a090c4be0e3d923d394f659e15fb7d200
in workspace/signedtotals against workspace/multitotal. A single
checked recurrence can bound several independent accumulations.
Derive a plan for each total using the original SSA, its own typed
term, zero start, closed failure, no captured prefixes, and the
largest possible number of charges through the first failed tick.
Select a field representation only for the slots independently
proved safe. Share the analyses, apply one transaction to the loop
and project every selected total at its original terminal use.

Target balance sheets, statistical moments, covariance and running
ledger totals. Include an unbounded or nonzero-start sibling that
must still panic, dependencies via a previous total, repeated and
skipped increments, aliases, short lengths, source-order missing
reads, effectful updates, failed projection guards and canonical
ABI behavior. Exercise signed, unsigned and mixed widths. Compare
release VM counters with interleaved ABBA and retain all regressions.
Check formal obligations and actual assembled words. Preserve judge,
corelib, cost tables, Sierra and VM semantics.

## Compiler

Commit 15db272875cfcd5a05a7ca8dc07de38d5400ef10 on perf/multi-totals.
The local results/multitotal.mbox replayed cleanly to tree
3ea794f924fb36229b34b719b2b4ca32960c7f76. Formatting, scoped Clippy
and all 104 release lowering tests passed.

The compiler collects one plan per eligible accumulator before
changing the loop. Each requires a private zero start, an unobserved
prefix, a typed contribution, a proven bound for all prefixes and an
existing terminal return. The checked tick establishes the maximum
number of charges, including the last charge before a possible
increment failure. Each plan must stand alone. The compiler retains
native operations that can still fail, including a separate sibling
with an unknown starting balance or a full i64 × i64 input. It does
not move array reads, writes, counter operations or checked arithmetic
past one another. It converts each promoted total back to its original
type at the exit. In a first draft shared panic handlers blocked the
paired u64 case entirely, leaving 210 words and 824,990 gas for 256
entries. The final matcher admits an empty forwarding jump without a
remapping to the same closed failure.

## Results

Apple M4 Max, macOS 15.3.1, release builds, interleaved ABBA. The
focused and ordered-effect suites and the local contract each have
a control and two identical comparisons. The figures include argument
construction and assertions. Dispatch also includes serialization,
storage and contract calls. The baseline already has the signed and
unsigned single-total optimizations.

| Case | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Five covariance statistics, 256 pairs | 11,822 → 7,246 | 1,534 → 264 | 1,289,480 → 742,980 |
| Two unsigned positions, 256 pairs | 7,714 → 5,682 | 767 → 261 | 824,990 → 586,370 |
| Signed changes, 256 pairs | 7,209 → 5,684 | 769 → 261 | 774,630 → 586,570 |
| First and second moments, 256 entries | 6,188 → 5,171 | 514 → 260 | 654,680 → 535,200 |
| Revenue and units, 256 lines | 6,700 → 5,937 | 514 → 260 | 705,880 → 611,800 |
| Mixed signed and unsigned inventory, 256 lines | 8,753 → 6,211 | 1,025 → 263 | 946,950 → 639,410 |
| Risk over two arrays, 256 pairs | 9,777 → 7,235 | 1,024 → 262 | 1,049,280 → 741,740 |
| Ordered audit with observed prefix | 560 → 523 | 48 → 36 | 59,260 → 54,720 |
| Inventory through local dispatch, 256 | 28,587 → 26,045 | 3,614 → 2,852 | 3,370,200 → 3,062,660 |
| Inventory through local dispatch, one | 537 → 545 | 44 → 47 | 315,300 → 316,310 |
| Five statistics, one pair | 92 → 106 | 4 → 9 | 9,380 → 11,130 |

Across 70 fixtures and 14 ordered-effect tests, 67 reduced steps
and gas and 60 reduced range checks. Eight used more gas and range
checks. Seven used more steps. The extra exit projections can cost
up to 1,750 gas, 14 steps and five range checks for a single entry.
Two unsigned positions still cost 140 additional gas at length two.
All paired fixtures of length three and above reduced gas and steps,
with range checks unchanged for three unsigned positions and lower
elsewhere. Empty inputs and all memory holes were unchanged. Five
standalone programs shrank, including covariance from 488 to 419
words. Positions grew from 210 to 230 and revenue from 228 to 243.

Dispatch improved on five of seven cases. Empty input was unchanged.
The two selectors, ABI, six reads, three writes, two local calls and
27 memory holes remained stable. Bytecode fell from 1,314 to 1,293
words and serialized Sierra from 699 to 687. The compiled hash
changed. These are local measurements. No execution time, proving time
or network fee improvement is inferred.

All 46 cursor applications, 101 unsigned totals, 119 signed totals,
146 language/application tests and 738 active core cases retained
their counters. Three upstream core tests remained ignored. The seven
reference classes retained their compiled hash, sizes, ABI and selectors.
Pair, Quad and skipped folding showed no changes. With optimizations
disabled, both compilers failed to materialize the 256-item literals
with the same offset overflow on all four arms. The 63 shorter
disabled-mode tests ran with unchanged counters.

## Assurance

Collective.lean proves agreement for an arbitrary collection of
private totals under a shared checked counter. It permits arbitrary
state, traces, partial operations and earlier stops in the unmodified
body independent of the selected prefixes. The proof assumes every
completed iteration contributes a value within each certified interval.
It proves that all prefixes fit and that final field decoding recovers
every original value. Programs.lean establishes the bound for each
of the seven examples, including all four corners of each product
interval and the signed subtraction. It checks the ordered projection
layout and that the checked casts must succeed under arbitrary
admissible witnesses. Encode.lean constructs complete instruction
streams independently, including the specialized first iteration,
checked first debit, recursive body, failure exits, hints and gas
constants. Lean 4.36.0 matched every assembled word, hint location
and hint string and rejected 110 targeted mutations. A fresh rebuild
matched the complete receipt.

The assurance assumes typed inputs, a faithful lift of reviewed
instruction templates to the arithmetic model, absence of observers
of promoted prefixes and sufficient resources. The Rust matcher,
the semantics of arbitrary CASM programs, gas exhaustion and
end-to-end execution on Starknet are outside this proof.

## Reproduction

Use the [release setup](../../fusion/README.md) and the exact commits
above. The review uses retained receipts and Lean.

```sh
python3 rounds/regions/multitotal/review.py
for tree in signedtotals multitotal; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/multitotal/translation.py --rebuild
out=$(mktemp -d "$PWD/results/multitotal.XXXXXX")
for script in effects fixtures; do
    python3 rounds/regions/multitotal/$script.py "$out/control_$script.json" --baseline signedtotals --candidate signedtotals
done
for pass in one two; do
    for script in fixtures effects; do
        python3 rounds/regions/multitotal/$script.py "$out/${script}_$pass.json" --baseline signedtotals --candidate multitotal
    done
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline signedtotals --candidate multitotal --application
done
for script in signedtotals/fixtures indexsum/fixtures advance/applications; do
    python3 rounds/regions/$script.py "$out/${script%/*}.json" --baseline signedtotals --candidate multitotal
done
python3 rounds/regions/multitotal/policy.py "$out/policy.json"
python3 rounds/regions/multitotal/contract.py "$out/inventory.json"
python3 rounds/flow/core.py "$out/core.json" --baseline signedtotals --candidate multitotal
python3 rounds/global/compile.py "$out/classes.json" --baseline signedtotals --candidate multitotal
```
