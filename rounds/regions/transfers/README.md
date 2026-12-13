# Conserved left-to-right transfers

Baseline workspace/payments bf7ad4e657962b4b6c74d9e373f8b7b2bc9a6439,
candidate workspace/transfers. Before measuring, target the existing
batch_transfer workload and related pure unsigned transfer loops. A
balance debited before the same amount is credited to a zero-based
total preserves balance + total = initial on every successful prefix.
The addition cannot overflow. Keep each debit with its exact panic and
withdrawal. Test removing the redundant credit and reconstructing it
once on successful return. Require an exact private generated loop,
identical source amount, no escapes, zero initial credit, no other
updates or observable intermediate state. Reject reversed order,
aliases and partial effects. Do not depend on assumed span length.
Keep all measurements including empty and short regressions, control
panic payloads and a storage-backed contract. Run paired release ABBA,
broad suites and Lean obligations. No changes to the VM, network or
judge.

## Compiler

Pilot be652719212f9049b3af90e520d37d7f022e7513 and final
f9b5a7bb7936c62b85bff23dd2ba42b5f92346f8 are on
perf/conserved-transfers. The local results/transfers.mbox export
replayed to tree 9db0fd5fa67f90c465aac728500d2306d76d47cc.
Formatting, scoped Clippy and all 99 release lowering tests passed.

Recognize the caller and its single private loop together before
gas, panic and destructor lowering. Check the monomorphized debit,
credit and optional widening wrappers, including forwarding assignment
bodies. Keep the debit in place. Recover spent from the initial and
final balances on a successful return. The second pass also recreates
the unused private zero only at exit. Existing dead parameter removal
then removes both redundant credit cells per recursive call.
Assignment and explicit forms are accepted for u8, u16, u32, u64,
u128 and u256 amounts. The balances and total are u256.

## Observations

Release comparisons on Apple M4 Max, macOS 15.3.1, Rust 1.97.1,
one Rayon thread. Each reported comparison used A B B A. A/A controls
and repeated comparisons matched exactly. These are local runner
resource counts including fixture setup and checks. The contract
uses a local dispatcher with three library calls, eight reads and six
writes, unchanged across both revisions.

| Case | Steps | Range checks | Holes | Estimated gas |
|---|---:|---:|---:|---:|
| Shared batch transfer of 96 u32 items | 2,940 → 1,893 | 288 → 195 | 97 → 1 | 315,020 → 202,850 |
| 96 full-width u256 amounts | 4,530 → 2,628 | 479 → 291 | 128 → 1 | 487,700 → 283,070 |
| Storage settlement, 96 u32 | 8,377 → 7,333 | 795 → 702 | 177 → 81 | 1,288,650 → 1,176,780 |
| Storage settlement, 256 u32 | 21,337 → 18,533 | 2,075 → 1,822 | 337 → 81 | 2,675,850 → 2,375,180 |
| Storage settlement, 96 u256 | 10,836 → 8,945 | 984 → 796 | 79 → 79 | 1,546,800 → 1,344,540 |
| Empty storage settlement | 599 → 613 | 28 → 30 | 80 → 81 | 456,190 → 457,740 |
| One-item storage settlement | 676 → 683 | 35 → 37 | 81 → 81 | 464,390 → 465,230 |

The pilot reduced the shared 96-item test to 2,087 steps. Removing
the carried zeros saved another 194. The final storage contract
retained its ABI and four external selectors. Compiled hash changed,
bytecode shrank from 2,211 to 1,850 words and serialized Sierra from
998 to 904. Of 130 focused cases, 86 reduced gas, 34 increased it and
ten negative controls retained all counters. The increases were in
empty and one-item successes and first-debit failures. That first
failure can spend 2,140 extra gas even though the first failing item
and payload are the same. Successful two-item tests can use one more
range check. Steps improved in 90 tests and increased in 20. No focused
test increased holes. The six contract cases include the separate
empty-dispatch hole cost shown above.

The same 130 tests passed with optimization disabled, constant folding
skipped and at Pair and Quad loop metering. The first two settings
retained all counters. Pair reduced gas on 68 tests and increased it on
52, Quad reduced it on 86 and increased it on 34. The focused Sierra
statement counts changed from 32,932 to 31,016 on Pair and 34,764 to
33,252 on Quad. These distributions exercise boundaries deliberately.

The 146 language and application tests and 738 active corelib cases
changed only on the four existing batch transfer workloads. Three
print tests remained ignored. Seven pinned class records were identical.
An independent rebuild reproduced all twelve bytecode receipts.

## Assurance

Conserved.lean models every finite trace, arbitrary successful
continuations, and the index of the first failing debit. It gives
counterexamples to accepting a nonzero opening credit or reversing
the source operands' execution order. Encode.lean uses the earlier
limb subtraction and field borrow proofs to lift both the actual debit
and caller recovery into that model. An independent Lean encoder
reconstructs both exact instruction templates, including every signed
word, hint text and position. The checker compares two forms at each
of six input widths with the standalone CASM compiler and assembler.
The twelve programs shrank from 439 to 205 words for narrow amounts
and 365 to 224 for full-width amounts. Lean rejected all 71 deliberate
instruction, operand, hint and branch mutations.

The proof assumes the reviewed template implements the lifted
arithmetic. It does not verify the Rust matcher, full VM transitions,
available gas, or storage execution. Runs assume sufficient resources
and no observation of a changed gas balance. The same source-level
panic may require a different initial gas budget. No fee, elapsed
time or end-to-end prover conclusions follow from these counters.

## Reproduction

Use the [release setup](../../fusion/README.md), workspace/payments
and workspace/transfers at the revisions above. Review runs Lean
4.36.0 using the retained words. Rebuilding requires both release
toolchains and their linked drivers.

```sh
python3 rounds/regions/transfers/review.py
for tree in payments transfers; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/transfers/translation.py --rebuild
out=$(mktemp -d "$PWD/results/transfers.XXXXXX")
python3 rounds/regions/transfers/fixtures.py "$out/control.json" --baseline payments --candidate payments
for pass in one two; do
    python3 rounds/regions/transfers/fixtures.py "$out/fixtures_$pass.json" --baseline payments --candidate transfers
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline payments --candidate transfers --application
done
python3 rounds/regions/transfers/policy.py "$out/policy.json"
python3 rounds/regions/transfers/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline payments --candidate transfers
python3 rounds/global/compile.py "$out/classes.json" --baseline payments --candidate transfers
```
