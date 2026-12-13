# Transporting ranges across real calls

Before measurement, compare with perf/global-ranges at
3032f7e9ba1f60f2d5596ffef5c202aac249a392. Hypothesis: when an argument is
a total unsigned widening, an internal function variant accepting the actual
source type can eliminate repeated overflow checks and redundant narrowing
in a large callee or a generated loop. This is a lowering change. Leave
the judge, Cairo source API, VM and Sierra operations alone.

Only use the original SSA value and a canonical unsigned type. Reconstruct
the original argument with a total upcast at entry. Preserve full-width
callers, parameter order, outputs, observable effects and panic paths.
Recursive specialization must be closed under every re-entry. Do not
specialize coupons, forbidden inline sites or mutually recursive SCCs.
Guard against clone growth and changes in implicit resource accounting.

Check the general parameter transformation and recursion in Lean, use
independent integer and effect oracles for successful and failing cases,
and inspect actual emitted programs. Measure runtime steps, holes, range
checks and gas in ABBA order against an A/A control and repeat. Check
real signature, Starknet, corelib and compiled class fixtures separately.

## Contract size follow-up

Standalone Cairo compilation keeps both top-level functions in recur.cairo
and packet.cairo. It grew by 54 and 13 printed lines respectively while the
generated loop shrank by 31. Isolate this risk in compiled Starknet contracts
with a narrow entry, a wide entry or both. Use the actual CASM bytecode word
count, include the Sierra length and require matching selectors, ABI and
compatibility. The expectation before this follow-up is that a narrow-only
contract can drop the original helper, while a mixed class may have to pay
for both variants. These additional contracts are constructed experiments.

## Measurements

Candidate `0d0d2535967b47126928469f66a52ace4ea91502`, branch perf/call-ranges.
Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0.
Each execution comparison interleaved A B B A with one Rayon thread. The A/A
control and the baseline counters matched. Both independent runs of the
focused and Starknet suites were byte-identical, as were the two complete
signature comparisons. These are test runner steps and estimated gas.

| Workload | Steps | Estimated gas | Range checks |
|---|---:|---:|---:|
| Generated loop, 256 iterations | 6,449 → 4,913 | 716,620 → 527,180 | 1,026 → 514 |
| Explicit recursion, 256 calls plus base case | 6,179 → 4,643 | 689,550 → 500,110 | 1,025 → 513 |
| 32 calls returning six pairwise sums | 2,868 → 1,588 | 348,780 → 158,700 | 384 → 0 |
| Ordered array writes across recursion | 478 → 448 | 49,940 → 46,240 | 32 → 22 |
| Expected accumulator overflow | 104 → 83 | 11,140 → 9,890 | 12 → 6 |

At 0, 1, 2, 64 and 256 iterations, each additional iteration saved exactly
6 steps, 740 gas units and 2 range checks in both examples. The cost per
iteration fell from 25 to 19 steps in the generated loop and 24 to 18 in
explicit recursion. Both still check the accumulator. Two expected panic
payloads, the unrestricted input, and the changing recursive argument passed.
11 of 16 focused tests improved. No measured execution counter increased.
All 87 Starknet tests, 738 active corelib tests (three pre-existing skips)
and 37 signature tests were unchanged. The seven existing classes retained
their interfaces, compatibility, sizes and compiled hashes. These figures
do not estimate network fees, compiler latency or proving time.

### Code size tradeoff

The [compiled classes](sizes.json) show when it is profitable to emit a
specialization. All eight fixtures matched on ABI and external selectors.

| Contract entry points | Serialized Sierra words | CASM bytecode words |
|---|---:|---:|
| Six sums, narrow only | 335 → 333 | 566 → 309 |
| Six sums, wide only | 325 → 325 | 566 → 566 |
| Six sums, both | 402 → 491 | 842 → 838 |
| Recursion, narrow only | 299 → 294 | 443 → 398 |
| Recursion, wide only | 291 → 291 | 443 → 443 |
| Recursion, both | 359 → 392 | 716 → 794 |
| Generated loop | 305 → 302 | 456 → 409 |
| Changing recursive input | 308 → 308 | 454 → 454 |

The local size estimator requires a greater than 20% decrease in the
estimated size of the callee. That gate does not account for all callers
together. Both versions of a helper may remain reachable. The mixed recursive
class grew 10.9% in CASM. The mixed sums class grew 22.1% in Sierra. This is
a reason to compare whole artifacts before adopting the change.

## Assurance

[Parameters.lean](Parameters.lean) proves recovery of arbitrarily many
typed arguments, preservation of results and traces for any finite recursion
depth under the call layout invariant, and a concrete accumulator theorem.
The layout proof assumes each source is valid on its edge. The Rust pass
uses actual unsigned upcast witnesses and refuses a conflicting recursive
edge. The lowering golden test intentionally favors every variant to exercise
this rejection separately from the real cost estimator. Its first harness
tried to change a shared Salsa snapshot and stalled. An independent database
fixed the test, then the full release run passed.

[Call.lean](Call.lean) and [translate.py](translate.py) check the reachable
caller and callee from packet.cairo against six checked sums for all typed
arguments. The translation checks compiler-reported word offsets, the call
destination, frame reads, modular additions, success tag and all six returned
values. Five deliberately corrupted variants must fail equality. The wide
helper outside this path is retained in the receipt. The changing-input
control retained identical CASM including offsets. The proofs assume source
specifications, supplied offsets and the restricted instruction semantics.
The Rust compiler, arbitrary control flow, effects of actual VM instructions,
and out-of-gas behavior remain outside the proof.

## Reproduction

Use clean worktrees workspace/global and workspace/calls, the unchanged
workspace/base at the challenge pin, and the Jezero commit specified in
[the baseline instructions](../global/README.md). Check retained results
or record new ones with the following commands.

```sh
set -eu
python3 -m unittest discover -s tests
python3 rounds/calls/review.py
out=$(mktemp -d results/calls.XXXXXX)
for tree in global calls; do
    for driver in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
    done
done
python3 rounds/calls/bench.py "$out/control.json" --candidate global
for pass in one two; do
    python3 rounds/calls/bench.py "$out/$pass.json" --application
    python3 rounds/flow/signature.py "$out/sig-$pass.json" --baseline global --candidate calls
done
python3 rounds/flow/core.py "$out/core.json" --baseline global --candidate calls
python3 rounds/global/compile.py "$out/classes.json" --baseline global --candidate calls
python3 rounds/calls/sizes.py "$out/sizes.json"
python3 rounds/calls/translate.py "$out/translation.json"
```

Formatting, Clippy and 269 release tests across lowering, Sierra generation
and the tests package passed. Local export results/call-ranges.mbox SHA-256
`8979bb30c06109ca1191de0f4887ca61b8faef6573228b0adeef90f11878fae4`
reapplied to a clean clone at the baseline with the same tree
`4ec32b6f55722135f931f4891035b5e64277020f`. Roll back with the previous
compiler and its matching artifacts.
