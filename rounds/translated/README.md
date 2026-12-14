# Share a proof between raw and transformed comparisons

Before measurement. Extend the small standalone order series once
its direct and joined proofs compose. If two offsets are ordered,
adding the same base preserves their order whenever both checked
sums exist. Likewise debiting them from a common balance reverses
the order. Conversely a successful comparison on the transformed
results can establish a comparison on the original data. More
generally two separately ordered quantities imply an ordering on
their totals, and a greater numerator with a smaller debit gives a
greater net amount.

Require exact typed integer relations. Preserve both original
overflow handlers, every observable operand evaluation, all live
difference values and all wrapping arms. Failure or a wrapped result
must never give an equation about the successful result. Do not
extend integer order through field arithmetic. Cancellation requires
an identical operand, not a shared bound or equal type. Guard against
branches with independent bases and joins exposing only one of the
operations. Keep search cost predictable and include saturation cases.

Measure against the prior standalone compiler. Check all integer
widths and signed extrema, original first failures, wrapped
remainders, swapped operands, quote and rebate limits, timestamp
ordering, calldata and storage. Quantify tested compile overhead,
step, builtin, memory and gas changes via A/A and ABBA repeated
execution, actual instruction review, mathematical proof and a
separate source oracle. Include unchanged examples, corelib, prior
comparison setups, and retain all adverse observations. Do not
alter the VM, corelib or judge.

## Review

Release 172685f8e → 4c02e13a8. Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. Two identical ABBA comparisons
and focused A/A controls. Across 2,867 new cases, 1,854 use less
estimated gas, 703 fewer steps and 551 fewer range checks.
Reverse-add cases include 75 with one extra step. Holes increase
by up to three in 170 cases. No gas regression. All fifteen prior
suites and the 737 selected core tests retain identical counters.

The 256 windows use 12,593 → 11,825 steps, 1,793 → 1,537 checks
and 1,384,710 → 1,289,990 estimated gas. For the large pricing
call with three local library calls, three storage reads and two
writes, steps change 33,497 → 33,110, checks 3,871 → 3,742,
holes 2,187 → 1,931 and gas 4,059,440 → 4,009,150. Serialized
Sierra changes from 527 to 406 words and compiled bytecode from
838 to 706. Class hashes change. ABI and syscall counts match.

The branch example drops from 12 to nine guards and 235 to
183 CASM lines. The same-base 300 example keeps all 302 guards
and 3,642 lines. Its median compiler CPU changes 832 → 847 ms
and wall time 1,118 → 1,147 ms on a busy host. The 256 independent
guard case keeps the same code with wall time 947 → 1,019 ms.
No compiler speedup claim. Formatting, scoped lint and all 79
selected compiler and lowering tests passed after inspecting
and updating the affected snapshot.

Run `python3 rounds/translated/review.py` at the challenge root.
This checks the Lean arithmetic lemmas, repeated VM measurements,
compiler samples and contract receipts. Use SUITES from review.py
to regenerate the paired runs twice with NEW.json --baseline
ordermeet --candidate translated, adding --application on the
language source. Repeat both translated sources with ordermeet
on both arms. Use uporder/corelib.py for core tests, contract.py
with a new JSON path for dispatch and compile.py --run in a fresh
output tree. Use clean release builds with locked dependencies.
The fourth series patch translate.patch applied to 172685f8e
gives tree d58b3ef49f8b14584405dcc4fc4fd01520c018c5.
The arithmetic proof assumes exact success arms and the stated
operand identities. Independent instruction checks are in
translatedcheck.
