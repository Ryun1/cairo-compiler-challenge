# Fusing checked arithmetic with a shared failure continuation

Before measurement, compare with perf/affine-selection at
1af0652ceaad9b0ad59b4bb04c89e2b61425200c. Hypothesis for lowering:
consecutive unsigned sums or left-associated differences have monotone
prefixes, so one directional downcast of the full bounded result can
replace all checks when the failure continuations and their arguments
are identical. This includes operations on unrelated runtime inputs.
Use existing Sierra and CASM instructions, with target policy gates.

Require one success predecessor per internal link, one use of its value,
unobserved wrapped outputs, identical widths, and no speculative effects.
Enforce a source interval of at most 2^128 values and check both signs
and intermediate bounds. Decline mixed operations, reversed subtraction,
live prefixes, calls, and distinct failures. Prove the monotonicity and
field range checks in Lean. Test actual emitted code and both failure
directions, including intermediate failures. Measure estimated gas,
range checks, steps and holes for success and early failure separately.
Early failure may pay for later arithmetic. Report that cost. Check
pinned Starknet tests, corelib, both account suites, class artifacts and
staking. Use an A/A control and interleaved ABBA trials on focused cases.
Do not alter judge inputs, prices, or VM behavior.

## Additional application hypothesis

After the original signature and staking samples showed no change, add
a new illustrative billing contract. Hypothesis: multi-component charges
on runtime data will benefit even when including serialization, dispatch
and storage. Compare 1 and 64 invoices with the same pre-existing balance.
Keep all storage reads, writes, syscall counts and returned totals. Include
a successful boundary charge. Compare ABI, selectors, Sierra and CASM words,
class hashes and estimated runner gas. This is a new application fixture,
separate from the original untouched consumer suites. Use the same A/A
control and two interleaved ABBA runs. Include input construction costs.

## Measured results

Candidate perf/constraint-fusion at 2019de76937d4b3b846c8c59a844788cde7467ef.
A clean replay of results/fusion.mbox (SHA-256
86c9158f3b52cc2c5490077e42cc720f28f574f0486d46b2effd60fdcf2c543f)
produced tree 20be7ae1839a223d5c4c7545ab35686380accce0. The patch can be
regenerated with git format-patch from the two compiler revisions.

Measured on Apple M4 Max (14 logical cores), macOS 15.3.1, Rust 1.97.1,
Lean 4.36.0, one Rayon thread per runner. A is the affine baseline and
B the new pass. All execution counters include the test harness and
assertions. The gas figures are runner estimates. No transaction fees,
wall time, throughput or prover speed are inferred.

| Local workload | Gas A → B | VM steps A → B | Range checks A → B | Holes A → B |
|---|---:|---:|---:|---:|
| 64-invoice batch after initial charge | 1321310 → 1249160 | 9458 → 8873 | 1062 → 867 | 331 → 331 |
| One invoice after initial charge | 326540 → 324320 | 638 → 620 | 54 → 48 | 16 → 16 |
| Charge up to u64 maximum | 201940 → 200830 | 326 → 317 | 28 → 25 | 9 → 9 |
| Corelib span and struct match | 39640 → 37290 | 277 → 269 | 7 → 5 | 92 → 83 |
| Corelib Keccak full block minus one byte | 419790 → 419220 | 382 → 377 | 24 → 23 | unchanged |
| 32 four-input sums | 132020 → 101940 | 902 → 710 | 96 → 32 | 289 → 257 |
| 32 sixteen-input sums | 350900 → 178740 | 2822 → 1478 | 480 → 32 | 289 → 257 |
| 32 sixteen-input differences | 304500 → 177140 | 2326 → 1430 | 480 → 32 | 321 → 289 |
| First addition overflows in 15 | 11050 → 5670 | 45 → 57 | 1 → 1 | 43 → 1 |
| Last addition overflows in 15 | 11050 → 5670 | 101 → 57 | 15 → 1 | 1 → 1 |

The invoice contract uses a library dispatcher. The batch builds 64
invoices, serializes them, accumulates charges in the contract and checks
the balance. It includes three library calls, three storage reads and
two writes in both arms. The ABI and ordered selectors were identical,
and both classes passed the compatibility check. The compiled class hash
changed. CASM fell from 763 to 708 words. Sierra grew from 399 to 403
words. A/A matched the baseline, and both ABBA comparisons agreed on
every counter and class field.

The 100 focused tests covered u8, u16, u32 and u64 across two, three,
seven and fifteen operations. The A/A control matched the baseline and
two ABBA trials agreed. All 96 chain tests used less estimated gas.
16 early failures took more steps, four extra for seven operations and
twelve extra for fifteen. Four tests for observable behavior and unsupported
arithmetic retained all counters. Unrestricted u128 sums and differences
exceed a single directional downcast's width and are excluded.

The first trial included 87 unchanged Starknet tests. Separate ABBA
screens found two improvements among 738 active corelib tests, three
existing print skips, no change on 37 Jezero SHRiNCS cases, and identical
class records for the seven original contracts. Staking canonical Sierra
and CASM were unchanged. The new invoice test is separate from those
previously pinned applications.

## Assurance and limits

The compiler plans after deduplicating failure blocks, before implicit
builtin arguments are inserted. Each link must have the same unsigned
core function, a single-use intermediate and an unused wrapped value.
Each internal success block has one predecessor and can only materialize
unboxed constants before the next operation. A reversed addition is
permitted. Subtraction must keep the partial result on the left.
All failure edges must lead to the same block or empty jumps passing
identical SSA values to a common continuation. The compiler checks bounds
and target capabilities and runs SSA validation before installing the
proposed graph. The success cost model accounts for materialization and
one final cast. It does not bound early-failure latency or class size.

Fusion.lean proves the equivalence between short-circuit arithmetic and
one final check for arbitrary lists satisfying the width bound. The field
model includes all intermediate cells, subtraction in the direction of
the actual CASM constraint, and the range-check equation on each branch.
Guards.lean checks the exact interval for each prefix, the hint decisions
and the local step bound. Emit.lean renders the complete listings for the
32 functions, including failure jumps, payloads and frame offsets.
translation.py uses Lean kernel reduction to compare these with actual
CASM and reject five corrupted listings.

Trusted boundaries include the correspondence of source fixtures and
CASM templates to those equations, Rust control-flow analysis, corelib,
the VM, the gas schedule and the compiler itself. The proofs use a common
failure outcome. They do not establish gas-exhaustion equivalence, precise
debug locations, or correctness of the entire compiler or contract.
The first Rust test attempted to use an append whose result was discarded
on panic. Baseline Sierra had already moved the append after both checks.
The corrected test returns the array on failure, making its contents
observable. The initial Python staking check compared tuples to lists
before serialization. The corrected checker normalizes the pins and the
entire ABBA trial was rerun. The original listing proof hit Lean's
recursion limit. Kernel reduction checked the same equations successfully.

## Reproduction

Run `python3 rounds/fusion/review.py` from the challenge root to check
the saved receipts and rerun Lean including mutation checks. Use the
pinned flow setup, workspace/base and adjacent Jezero checkout as in
rounds/affine. For fresh receipts, prepare clean workspace/affine and
workspace/fusion checkouts at the above revisions and run the following.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in affine fusion; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/fusion.XXXXXX")
python3 rounds/fusion/bench_fusion.py "$out/control.json" --baseline affine --candidate affine
python3 rounds/fusion/bench_fusion.py "$out/one.json" --baseline affine --candidate fusion --application
python3 rounds/fusion/bench_fusion.py "$out/two.json" --baseline affine --candidate fusion
python3 rounds/flow/core.py "$out/core.json" --baseline affine --candidate fusion
python3 rounds/flow/signature.py "$out/sig.json" --baseline affine --candidate fusion
python3 rounds/global/compile.py "$out/classes.json" --baseline affine --candidate fusion
python3 rounds/fusion/translation.py "$out/translation.json"
python3 rounds/fusion/consumer.py "$out/staking.json"
python3 rounds/fusion/contract.py "$out/invoices.json"
python3 rounds/fusion/review.py "$out"
```
