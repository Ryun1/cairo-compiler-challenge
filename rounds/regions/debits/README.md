# Checking an entire chain of u256 debits

Baseline ledger at 31eece53498ceca9814ea5f98a375a0867cd923b.
Candidate workspace/debits. No change to the VM, judge, corelib, cost
tables, ABI or source programs. The additive regions require a different
proof. Here the only supported shape is a nonempty left spine of
unsigned checked subtractions. Every intermediate balance must be used
exactly once as the next minuend. Retain only an identical immediate
error return at every check. Preserve the installed expectation and
payload. Reject cancellation across additions, independent debits,
right-associated subtraction and any intervening behavior.

Before measuring, write R for 2^128 and n for the number of debits,
at most 256. Let A be the initial amount and B and C the sums of the
low and high debit limbs. Split A.low + nR − B into qR + r, so 0 ≤ q ≤ n
and n−q is the exact borrow. Test A.high + q − (C+n) by a field
subtraction and a second split. A valid nonnegative result is below R.
A negative result is at least −nR, so its canonical field encoding is
above R. Require bounds before all operations and prove the sole
negative field representation cannot alias a valid success.

Pilot at three operations with at least six original range checks and
at most four needed on success. Explicitly require support for field
subtraction and immediate constants as well as the original field-sum
operations. Measure both low-split arms, including full and zero borrow,
first and final failure, over-large aggregate debt, mixed-width inputs,
custom operators, escape, panic priority and multiple independently
closed regions. Inspect code size and gas in a non-cryptographic balance
contract with real storage and dispatch. Use A/A, repeated interleaved
A B B A release counter trials, broad application and corelib suites,
and independent Lean validation. Keep adverse and rejected cases.

## Release measurements

The first compiler pilot acb98158e7be539bd1d9480b5cd9c05a2c95f161
lost estimated gas on six cases where debits came from scalarizable
local definitions or the initial amount was reused in a subtraction.
In particular, converting three u128 values before debiting raised one
gas estimate from 10,420 to 11,530. The final compiler at
d36b7f1c675b916090680f1ea2e6950113681a52 leaves those cases alone.
Both sets of results are retained. The two commits replayed via git am
to tree 7903d0adecd19b0a28990fb53bed23e12a0d88d7. The local patch
results/debits.mbox has SHA-256
0da952bc0f941c6d10488e019bc35ed8f2bbe3375a58d085bacf732c591cbb6e.

The paired release runs on an Apple M4 Max, macOS 15.3.1, Rust 1.97.1,
used one Rayon thread. All active counters repeated exactly in A/A
and two independent A B B A trials for each focused suite. These are
VM steps, builtin uses, memory holes and Cairo test gas estimates.

| Operation | Steps | Range checks | Memory holes | Estimated gas |
|---|---:|---:|---:|---:|
| Storage batch, 64 payments | 14,623 → 13,279 | 1,302 → 1,046 | 649 → 393 | 1,955,830 → 1,807,350 |
| Storage batch, 64 maximum low-half payments | 14,998 → 13,014 | 1,302 → 918 | 393 → 713 | 1,990,770 → 1,768,690 |
| Eight calls, three debits each, no borrow | 430 → 398 | 48 → 32 | 97 → 105 | 58,260 → 57,460 |
| Eight calls, fifteen debits each, no borrow | 1,678 → 782 | 240 → 32 | 193 → 105 | 206,100 → 95,860 |
| Eight calls, fifteen debits each, full borrow | 1,814 → 734 | 240 → 16 | 73 → 145 | 206,100 → 95,860 |

The local storage contract opens a balance, processes four charges per
payment and reads the resulting balance via library dispatch. Each
transaction test includes argument construction and result assertions.
All five tests retained three library calls, six storage reads and
four writes. The ABI and selectors matched. The compiled class fell
from 1,639 to 1,526 bytecode words and 728 to 683 serialized Sierra words.
The compiled hash changed. This fixture measures local execution only.

Of the 85 focused cases, 60 reduced gas estimates and 25 matched.
Steps and range checks improved on 40 and increased on 17 intermediate
or early failures. For example, a 256-debit stress case failing on its
first operation cost 33 → 558 steps and 1 → 4 checks. The original panic
payload was preserved. Memory holes rose in 24 cases, especially on the
narrow low-split path. This prevents a uniform resource-improvement claim.
The longest 257-debit cases verify a scalar tail after
the first 256. The 98 release lowering tests, formatting and scoped
Clippy passed. All 146 language and application tests and 738 active
corelib tests had identical counters, with three print tests ignored. The
seven pinned compiled classes were unchanged. A fresh bytecode rebuild
matched the retained proof and word receipts.

## What is checked

Debit.lean proves each field subtotal exact, the bias and borrow
identity, the two high-limb cases, complete checked arithmetic and
unchanged failure and success continuations. It quantifies over
arbitrary typed limb lists up to the cap and arbitrary satisfying split
hints. EncodeDebit.lean independently encodes the exact signed words for
the two splits, field equations, range-check pointer, returns and panic
string. The translator decodes the real operand references, checks the
whole program against this template including hint text and positions
and proves the recovered arithmetic agrees with sequential subtraction
for all input values of each of six assembled functions. The three-debit
function shrank from 157 to 100 words. The fifteen-debit function shrank
from 697 to 124. All 28 corruptions of operands, flags, immediates, branch
data, range checks, returns or hints failed their proof obligations.

These proofs use the earlier sum and split lemmas. They assume the
semantics of the reviewed instruction templates and the canonical
corelib subtraction. They do not verify the compiler matcher, the VM,
gas exhaustion behavior or the contract as a whole. No prover was run.

## Reproduction

Use the clean pinned ledger and debits checkouts and the
[release setup](../../fusion/README.md). The first command rechecks
the receipts and reruns Lean 4.36.0. Rebuilding also requires both
compilers and the linked drivers.

```sh
python3 rounds/regions/debits/review.py
for tree in ledger debits; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
done
python3 rounds/regions/debits/translation.py --rebuild
out=$(mktemp -d "$PWD/results/debits.XXXXXX")
for script in fixtures adverse; do
    python3 rounds/regions/debits/$script.py "$out/${script}_control.json" --baseline ledger --candidate ledger
    for pass in one two; do
        python3 rounds/regions/debits/$script.py "$out/${script}_${pass}.json" --baseline ledger --candidate debits
    done
done
for pass in one two; do
    python3 rounds/language/examples.py "$out/language_${pass}.json" --baseline ledger --candidate debits --application
done
python3 rounds/regions/debits/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline ledger --candidate debits
python3 rounds/global/compile.py "$out/classes.json" --baseline ledger --candidate debits
python3 rounds/regions/debits/translation.py "$out/translation.json"
```
