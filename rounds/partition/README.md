# Using both sides of an integer comparison

Compare cairo-lang-lowering with perf/induction
`bc16facae69897cb00174267595f7438002f4152`. A single directional
downcast can only expose one side of a guard. The hypothesis is that
the existing Sierra bounded_int_constrain can expose both at the same
range-check cost and reduce secondary branch checks, memory holes and
gas. Nested guards should refine an existing interval. Track demand
through guards and merges so unused proofs cost no runtime operations.

Retain every observable difference result, panic payload, ordered effect,
wide argument and join. Require exact, nonempty, disjoint, exhaustive
intervals and a unique incoming edge dominating each use. Check the
boundary arithmetic, both argument orders, clipped ranges and downstream
dependencies in Lean and compiler tests. Assess the actual CASM, all byte
inputs, boundary cases and gas on both paths with an A/A control and two
ABBA comparisons. Compare Starknet, corelib formatting, SHRiNCS account
validation and compiled classes separately. Potential regressions include
branch padding, code size, a slow untaken edge, extra compiler work and
incorrect reuse of a local fact after a merge. No new instructions or
changes to the challenge judge.

## Staking compilation check

Before running the larger consumer, compare the complete pinned Starknet
staking program at the same two revisions. Check deterministic Sierra and
CASM and screen fresh Cairo-to-Sierra time (including database creation,
excluding rendering and Sierra-to-CASM). Run A/A and two independent ABBA
comparisons, three cycles each. Require both opposing pairs to clear 3%
and the measured variation before reporting a speed change. A larger
dependency graph could expose planning overhead even when none of the
generated arithmetic changes. Do not draw execution conclusions from
static program size or the compiler timer.

## Results

Candidate `e6c426dc51cb7c839504e2e4d61fe9b129c74861` on perf/partition.
Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1 and Lean 4.36.0.
The test runner includes assertions and any harness costs. Every deterministic
comparison used one Rayon thread in ABBA order. The focused A/A matched
both independent comparisons. The repeats for focused tests, Starknet and
the independent Jezero signature suites were byte-identical. Corelib and
compiled classes each had one ABBA screen.

| Workload | Estimated gas | VM steps | Range checks | Memory holes |
|---|---:|---:|---:|---:|
| 64 two-way shifts | 207,660 → 107,180 | 1,223 → 1,003 | 103 → 64 | 652 → 1 |
| 64 guarded ASCII encodings | 275,220 → 138,900 | 1,530 → 1,218 | 170 → 118 | 847 → 59 |
| 15 nested interval cases | 65,800 → 32,350 | 423 → 286 | 48 → 28 | 165 → 10 |
| 36 digit conversions | 134,060 → 120,740 | 842 → 764 | 88 → 62 | 359 → 339 |
| Corelib hex formatting | 1,632,850 → 1,583,460 | 14,525 → 14,126 | 2,257 → 2,124 | 1,607 → 1,589 |
| SHRiNCS BLAKE2s validation | 56,460,600 → 56,420,220 | 417,922 → 417,573 | 76,833 → 76,760 | 13,328 → 13,317 |
| SHRiNCS SHA-256 validation | 4,224,664,845 → 4,224,624,715 | 2,336,258 → 2,335,913 | 379,002 → 378,931 | 21,969 → 21,955 |

All 13 focused cases improved, including both expected overflow payloads.
The generator produced 2,148 assertions and covered every byte on seven
functions. The digit probe retained checked overflow at 169. Its low arm
had 13 padding cells, down from 15. Four of 738 active corelib cases used
less gas, fewer steps, checks and holes. Three pre-existing skips remain.
The change recovers some of the [previous round's](../induction/README.md)
extra holes. Hex formatting still uses 27 more holes than before both
rounds. The original 87 Starknet tests were unchanged.

20 of 37 signature cases used less gas. No measured execution counter
increased against perf/induction. Neither suite changed syscall counts.
SHRiNCS validation still makes 4,524 SHA-256 block calls on the SHA path.
The improvements in end-to-end runner gas are 0.072% for BLAKE2s and
0.00095% for SHA-256. The same optimization has a much larger effect on
the selected arithmetic examples than it does on account validation.
Bytecode fell from 38,062 to 37,789 words for BLAKE2s and from 37,852 to
37,575 for SHA-256. Both compiled class hashes changed. All seven classes
preserved their ABI, ordered selectors and compiler compatibility. Five
retained identical class metrics and compiled hashes.

### Starknet staking

The pinned staking project decreased from 84,658 to 84,590 Sierra
statements, 534 to 533 functions and 78,242 to 78,176 printed CASM lines.
Repeated outputs were byte-stable within each compiler. These static sizes
do not predict staking fees. The timing screen found no reliable speed
change. Each column is a median over three fresh builds at that position.

| Trial | A first (ms) | B first (ms) | B last (ms) | A last (ms) | B/A changes |
|---|---:|---:|---:|---:|---|
| Same build | 3,225.8 | 3,112.0 | 3,115.5 | 3,096.0 | −3.53%, +0.63% |
| Comparison one | 3,088.5 | 3,095.3 | 3,102.1 | 3,103.3 | +0.22%, −0.04% |
| Comparison two | 3,115.8 | 3,144.5 | 3,167.5 | 3,161.2 | +0.92%, +0.20% |

## How it works

The lowering pass uses a literal comparison only when both difference
payloads are unused. It maps the original result arms to the low and high
integer ranges, including when the literal is on the left. The incoming
type may already be a bounded interval. Each outgoing range must be
nonempty. A new witness is visible only below its unique branch entry.
The previous evidence is restored at the next block before analyzing
its incoming edges.

Planning appends links from each virtual result to its operands. The
single reverse traversal activates only dependencies of rewritten uses.
A branch can feed another branch through a narrower merged operand.
When both sides need evidence, the compiler emits bounded_int_constrain
with the precise pair of return types. One live side uses a directional
downcast. Zero live sides retain the original comparison. All emitted
operations already exist in Sierra and CASM.

## Assurance boundary

[Partition.lean](Partition.lean) shows equivalence of the two implementations
of the high-side range check, including canonical field subtraction with
a negative immediate. A structural proof covers arbitrary finite trees of
these decisions, literals and bounded subtract-then-add leaves. It proves
both existence and uniqueness of the expected output for every admitted
input, including adversarial range-check cells and branch choices.
[Demand.lean](Demand.lean) proves that a reverse scan on ordered edges
produces the least dependency-closed set containing the original uses.
The compiler checks the edge-order assumptions with debug assertions.

[validate.py](validate.py) obtains decision trees from the complete
emitted CASM of six functions, including a u128 boundary and a merged
input. Lean checks the extracted arithmetic against independent source
specifications for every value in the stated domain. For merged, this
domain includes every byte and 999. Six corrupted frame references,
branches, hints and return values must fail decoding. Three well-formed
arithmetic mutations must decode successfully and fail the Lean proof.
The two negative controls keep byte-identical CASM. The Python
[decoder](decode.py), the mapping of the fixed entry frame and prologue,
the compiler's SSA and dominance analysis, and source specifications
remain trusted. There is no proof here for gas exhaustion, the complete
VM or arbitrary Cairo programs.

## Reproduction

Review the committed receipts from the challenge root. To generate
new ones, use the same release builds in workspace/induction and
workspace/partition, the pinned workspace/base, Jezero snapshot
`43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb` and the existing offline
staking sources from [the flow setup](../flow/REPLAY.md).

```sh
set -eu
python3 -m unittest discover -s tests
python3 rounds/partition/review.py
out=$(mktemp -d "$PWD/results/partition.XXXXXX")
for tree in induction partition; do
    for driver in signature classes staking; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
    done
done
python3 rounds/partition/partition.py "$out/control.json" --baseline induction --candidate induction
for pass in one two; do
    python3 rounds/partition/partition.py "$out/$pass.json" --application --baseline induction --candidate partition
    python3 rounds/flow/signature.py "$out/sig-$pass.json" --baseline induction --candidate partition
done
python3 rounds/flow/core.py "$out/core.json" --baseline induction --candidate partition
python3 rounds/global/compile.py "$out/classes.json" --baseline induction --candidate partition
python3 rounds/partition/validate.py "$out/translation.json"
python3 rounds/partition/consumer.py "$out"
```

The generic Cargo-based linker selects the actual release artifacts.
The older staking-only linker could not distinguish the multiple compiler
profiles in this workspace. Formatting, Clippy, 330 compiler release
tests, 84 debug lowering tests and 22 challenge tests passed. The local
export results/partition.mbox has SHA-256
`066e6d4c7e9fc236fee5b55731ded573dc052ea041ccd886297300b16390439d`.
It reapplied to a clean clone at the baseline with matching tree
`ef66a755bb5722893736e5987ef4b0c3cdf8da3e`. The previous compiler
and its matching artifacts restore the one-sided guard strategy.
