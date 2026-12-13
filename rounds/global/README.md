# Global unsigned representation analysis

Baseline de542b264538ae2996a6a6c55018236f67d5374c (perf/proof-product).
Hypothesis before running the new compiler: using the least unsigned interval
containing every incoming typed value at a join can remove checked arithmetic
and subsequent narrowing operations even when different branches carry
different widths. The owner is cairo-lang-lowering. Reuse existing Sierra
operations. Do not change the fixed judge, corelib or VM.

Each predecessor must contribute a typed lossless witness or exact literal.
A missing input, an unknown wide alternative or a back edge cannot justify
eliminating an overflow path. Preserve any escaping wide value and keep
ordered effects and panics. Transport a new representation only on demand.
Check interval and representation invariants in Lean, validate lowered SSA,
exercise successful and failing paths against independent integer oracles,
and compare actual compiled instructions. Measure gas estimates, range checks,
steps and holes in ABBA order with a control and repeat. Also check unmodified
Starknet, corelib and Jezero workloads and compiled class size and interfaces.
Hypothesized risks include extra spills, additional type declarations, missed
inputs at nested joins and incorrect propagation through an unknown edge.

## Results

Candidate `3032f7e9ba1f60f2d5596ffef5c202aac249a392` on perf/global-ranges.
All changes below are relative to the product baseline above. Apple M4 Max,
14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0. The order was
ABBA, one Rayon thread. The separate A/A control matched and the repeated
arithmetic and signature receipts were byte-identical. Costs include test
harnesses and all assertions. Gas is estimated by the runner.

| Workload | VM steps | Estimated gas | Range checks |
|---|---:|---:|---:|
| 40 branch additions and conversions | 1,143 → 743 | 157,800 → 76,200 | 80 → 0 |
| 80 nested branches retaining the original wide value | 2,888 → 2,088 | 379,900 → 216,700 | 160 → 0 |
| 40 conversions where narrowing can still fail | 1,210 → 1,010 | 149,300 → 109,300 | 80 → 40 |
| 40 unsigned subtractions | 1,101 → 781 | 153,600 → 80,000 | 80 → 0 |
| 40 paired branch results | 1,499 → 1,139 | 193,400 → 115,800 | 80 → 0 |
| 128 iterations with a branch in the body | 4,144 → 3,626 | 450,920 → 390,090 | 514 → 385 |
| SHRiNCS BLAKE2s validation | 420,573 → 420,445 | 56,775,640 → 56,724,700 | 77,102 → 77,047 |
| SHRiNCS SHA-256 validation | 2,338,920 → 2,338,791 | 4,224,980,885 → 4,224,929,945 | 379,271 → 379,216 |

Six of seven focused cases improved. All 245 generated assertions passed.
The unbounded branch retained all 22 lines of CASM. Across the application
tests, all 87 Starknet and 738 active corelib cases were unchanged. Corelib
had three previously ignored tests. 16 of 37 signature cases improved,
with no observed resource increases or changed syscall counts. The two
account classes shrank by 1.38% in bytecode words. SHA-256 went from 39,380 to 38,836 and BLAKE2s from
39,592 to 39,046. Their compiled hashes changed. The other five classes
retained their compiled hashes. All seven matched on ABI, ordered selectors
and compiler compatibility. No live fee, compile time or proving claim.

## Scope of the checks

[Merge.lean](Merge.lean) proves the interval is a least enclosing bound
and every certified incoming value survives transport and restoration
with its modeled effects. Its premise needs the complete predecessor
list and valid typed sources. The Rust implementation collects edges
directly and bails out on incoming matches or back edges. This change
optimizes a branch *inside* a loop. It does not infer an induction variable
bound or summarize recursive calls.

[translate.py](translate.py) round-trips the complete generated instructions
of two examples through [Branch.lean](Branch.lean) and proves agreement
with manual source specifications for every typed input. This includes
the success tag and the original wide result. The programs shrink from
52 to 9 and 56 to 13 CASM lines. Four mutations to offsets, the flag,
constant and stack reference must fail the semantic proof. A first check
of the wrong constant hit Lean's recursion limit. Increasing the limit
allowed the check to confirm a failed equality for each mutation.
These are proofs in a restricted model with explicit frame layout, field
addition and word-relative forward jumps. The compiler's extraction of
predecessors, arbitrary effects, full VM semantics, and failure payloads
remain outside the theorems.

## Reproduction

Check the committed data without a compiler build from the challenge root.

```sh
python3 -m unittest discover -s tests
python3 rounds/global/review.py
```

For a fresh run, use clean worktrees workspace/proof and workspace/global
at the two commits above and workspace/base at the challenge pin. The sibling
starknet-zig repository must contain Jezero 43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb.

```sh
set -eu
out=$(mktemp -d results/global.XXXXXX)
for tree in proof global; do
    for driver in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
    done
done
python3 rounds/global/bench.py "$out/control.json" --candidate proof
python3 rounds/global/translate.py "$out/translation.json"
for pass in one two; do
    python3 rounds/global/bench.py "$out/$pass.json" --application
    python3 rounds/flow/signature.py "$out/sig-$pass.json" --baseline proof --candidate global
done
python3 rounds/flow/core.py "$out/core.json" --baseline proof --candidate global
python3 rounds/global/compile.py "$out/classes.json"
```

The compiler passed rust_fmt, clippy and 268 release tests across lowering,
Sierra generation and the tests package. The local export results/global-ranges.mbox
applies to the baseline above and has SHA-256
`6d50af2e259583a31a49ee53318e8d9ad7757b0543519e27f4549339fe4cf3c8`.
Roll back by using the baseline compiler and its matching class artifacts.
