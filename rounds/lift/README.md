# Recovering bounded integer expressions inside field arithmetic

Before measurement, compare perf/constraint-fusion
2019de76937d4b3b846c8c59a844788cde7467ef against the field representation
pass in cairo-lang-lowering. In the pinned Jezero BLAKE2s chain, finish_chain
builds a 64-bit word from two 32-bit inputs and later assembles another word
from modular residues. chain_value assembles four lanes into a u128.
Each uses felt252 arithmetic and a checked conversion back to unsigned.
Hypothesis: preserve the actual typed evidence through the field expression
and use a total upcast or a cheaper directional check at conversion. Reuse
evidence across joins, shared uses and ordinary unsigned arithmetic. Expect
a benefit specifically on BLAKE2s. Report all results, including regressions.

Require exact core function identities and typed inputs. Every intermediate
must be nonnegative and at most 2^128-1. Reject wrapping, unknown operands,
noncanonical types, division and missing target capabilities. Keep partial
failures and their payloads, including the two-word result of an unrestricted
felt split. Retain values for other users. Validate the arithmetic, concrete
output, both branches of partial casts, byte and word boundaries, ordered
effects, signed and field controls. Compare A/A and repeated ABBA runner
counters, full signature suites, corelib, Starknet, class and staking
artifacts. No judge, VM or tariff changes. Cost risks include temporary
materializations, dead casts, branch alignment and class growth.

## Results

The candidate is perf/field-representation at
`4243fdf4e0fb52f980ad9b194ab85b184edbcfeb`. Replaying its patch on the
baseline reproduced tree `874e48647879fcffb6385e30e021192965817fd0`.
The machine was an Apple M4 Max with 14 logical cores, macOS 15.3.1,
Rust 1.97.1 and Lean 4.36.0. Release builds ran in ABBA order. A is
the previous fusion pass and B includes the additional field optimization.

Two independent ABBA trials produced identical signature receipts for
unmodified Jezero at `43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb`.
The SHRiNCS BLAKE2s account validation test includes a storage read and
write. Both stayed present along with three execution-info calls and
2,373 bitwise instances.

| Account validation | A | B | Reduction |
| --- | ---: | ---: | ---: |
| Runner estimated gas | 56,420,220 | 54,014,190 | 4.26% |
| VM steps | 417,573 | 399,698 | 4.28% |
| Range checks | 76,760 | 67,977 | 11.44% |
| Memory holes | 13,317 | 12,945 | 2.79% |

Ten of 20 BLAKE2s tests used less gas. All 17 SHA-256 cases were
unchanged. No measured runtime counter increased. BLAKE2s test program
statements fell from 40,633 to 40,578. The BLAKE2s account changed
compiled hash, with bytecode down from 37,789 to 37,484 words and
serialized Sierra up from 33,014 to 33,031 words. All seven compiled
classes preserved ABI, ordered selectors and compiler compatibility.
The other six class records were unchanged. Staking canonical Sierra and
CASM digests were identical across builds.

All 87 existing Starknet tests and 738 active corelib tests had identical
resource counters. The three previously ignored print tests stayed ignored.
In particular, the ERC20 transfer still used two Pedersen builtin instances.
These measurements establish runner and artifact outcomes only. Network
admission, fees, proving cost, and compilation latency remain unmeasured.

## Focused checks

An A/A control showed no change. Both ABBA comparisons agreed across all
21 focused tests. All used less gas. Example totals include harness overhead
for 64 calls per row.

| Inputs and result | Gas A → B | Steps A → B | Range checks A → B |
| --- | ---: | ---: | ---: |
| Two u32 to u64 | 231340 → 83500 | 1284 → 836 | 128 → 0 |
| Two u64 to u128 | 237740 → 83500 | 1156 → 836 | 64 → 0 |
| Four u32 to u128 | 295340 → 121900 | 1732 → 1220 | 64 → 0 |
| Fallible u32 conversion | 157740 → 110380 | 1284 → 1028 | 160 → 64 |
| Two packed residues | 335020 → 199980 | 2052 → 1732 | 512 → 384 |

Python computes expected results independently of the compiler. The
boundary tests include field wrap, signed and unsigned inputs, a value
requiring two limbs, mixed branches and failure with an exact panic payload.
The shared-value test observes the field expression before and after the cast.
The Rust tests also change target capabilities within a single database.
Formatting, Clippy and the selected release compiler suites passed with
398 tests and one ignored doctest.

## Assurance boundary

Lowering plans a bounded replacement only when actual unsigned inputs
support the interval calculation. It resolves demand backwards from uses,
preserving field consumers and avoiding unused conversions. Joins need
valid witnesses on both paths. An unknown input, unsafe intermediate or
unsupported operation keeps the original computation. The local cost
policy cannot guarantee a global minimum or a smaller class.

Field.lean composes the earlier arithmetic certificate and range-check
equations for total and partial conversions, shared results and a split
whose upper limb must be zero. Emit.lean evaluates arithmetic stack writes
and proves the eight fixture calculations, including both merge paths,
the one-sided check and residue bounds. translation.py compares every
line of each candidate listing against a Lean template by kernel reduction.
Six changed constants, offsets, jumps or hint comparisons must fail.
The baseline listings are retained for comparison.

The source-to-model correspondence, Rust analysis, template interpretation
of control flow and range-check groups, VM and corelib remain trusted.
The listing checks cover these fixtures. No whole-compiler or whole-account
equivalence proof, gas-exhaustion guarantee or general optimality proof is
claimed.

## Reproduction

Run `python3 rounds/lift/review.py` to check retained measurements and
rerun Lean and the negative tests. Use `python3 -m unittest discover -s tests`
for the existing challenge tests. To generate new measurements, follow
the flow setup and pinned dependencies from rounds/affine. Prepare clean
workspace/fusion and workspace/lift trees at A and B. Use the adjacent
Jezero checkout containing the pinned revision and run from the challenge root.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in fusion lift; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/lift.XXXXXX")
python3 rounds/lift/bench_lift.py "$out/control.json" --baseline fusion --candidate fusion
python3 rounds/lift/bench_lift.py "$out/one.json" --baseline fusion --candidate lift --application
python3 rounds/lift/bench_lift.py "$out/two.json" --baseline fusion --candidate lift
python3 rounds/flow/core.py "$out/core.json" --baseline fusion --candidate lift
python3 rounds/flow/signature.py "$out/sig.json" --baseline fusion --candidate lift
python3 rounds/flow/signature.py "$out/sig2.json" --baseline fusion --candidate lift
python3 rounds/global/compile.py "$out/classes.json" --baseline fusion --candidate lift
python3 rounds/lift/translation.py "$out/translation.json"
python3 rounds/lift/consumer.py "$out/staking.json"
python3 rounds/lift/review.py "$out"
```
