# Fuse signed updates with one unrestricted opening balance

Before measurement. Reuse closed-region recognition and evidence
for typed unsigned subtotals on signed addition DAGs and subtraction
spines. A full signed balance can be negative. Enforce at most one
unrestricted occurrence on each root expansion. All other terms
must carry actual nonnegative typed bounds. Prove that a subtotal
fits the signed target and that every intermediate containing the
pivot lies between the pivot and root. Keep one original signed
check including both directional failures. Reject observed wrapped
values, incompatible handlers, calls, shared live intermediates,
oversized subtotals and nonmonotone cases. The field shortcut for
full-width unsigned addition must stay disabled here.

Compare generated signed invoices, including per-batch totals,
Starknet dispatch, calls, early and late failures, wrong directions,
shared prefixes and real decoded quantities. Compare success, panic
and class costs separately against the previous compiler. Check
existing unsigned behavior and mixed controls. Early failures may
execute extra pure arithmetic. Report this tradeoff alongside steps,
gas, holes and range checks. Confirm exact output and first panic
with a reference evaluator, and verify the region argument in Lean.

## Results

88ba4bae3 versus 7972960fe, release, Apple M4 Max, macOS 15.3.1,
rustc 1.97.1, one Rayon thread. The first prototype left every one
of the 579 probes unchanged. Distinct inlined panic blocks had the same
closed constant payload but different identities. Only identical
concrete core panic functions returning the same freshly constructed
variant with no other operands or operations now qualify.

A/A and two ABBA cycles matched. Of 579 probes, 478 reduced estimated
gas and 422 reduced both steps and range checks. A 32-term i128 row
took 179 → 86 steps with 32 → 1 checks. On 256 eight-charge invoices,
steps were 20,011 → 14,635, checks 2,305 → 513 and estimated gas
2,418,350 → 1,755,310. The other eleven suites (3,807 probes)
and all 738 active core tests had unchanged counters. Scoped Clippy
and 138 release compiler and lowering tests passed.

There were 44 step increases, all initial failures. Forty came from
spines with at least three terms. Four came from the shared node
graphs. At the extreme, 62 → 92 steps, memory holes 94 → 1 and
estimated gas 20,640 → 9,170. No other resource increased.
The reviewer pins the exact 44 names including shared cases, which
use a different index from the linear failures.

The deployed-class comparison includes the generated wrapper and a
local call harness with storage, a setup row and output checks.
The 256-row case took 33,505 → 31,192 steps, 4,128 → 3,357 range
checks and 3,897,080 → 3,611,810 estimated gas. Each still makes
three library calls, three reads and two writes. Sierra words changed
420 → 414 and CASM 828 → 705. Selectors and ABI matched. These
figures do not estimate network fees or proof time.

## Reproduction

Run `python3 rounds/drift/review.py` for both cycles, controls,
deployable class, dispatch and Lean proof. With release worktrees
workspace/{residual,drift}, generate new receipts using
`python3 rounds/drift/fixtures.py OUT.json --baseline residual --candidate drift`
and `python3 rounds/drift/contract.py DISPATCH.json` with unused
driver paths. The mathematical proof assumes the recognized region,
typed inputs and unobservable pure intermediates. See ../driftcheck
for independent comparison of emitted implementations.
