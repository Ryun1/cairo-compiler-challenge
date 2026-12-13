# Revisit the specialized helper call

Before measurement. Compare af2058f56 (A) and 4f3c798be (B) on the
same sources that exposed the remaining calls in ledgercheck. Expect
the default spread callers to approach forced inlining after the compiler
learns their argument widths. Check every public root of the shared
module and separately the single-caller code size. Preserve never-inline
and always-inline controls. Record larger images, instruction or RC
regressions, and any semantic difference including failures and logs.

Add targeted probes. Record an event before a legal helper then fail
in the caller, write within a helper, trap on an intermediate, use a
possible signed multiplication overflow, exceed the proposed arithmetic
size limit, and call a helper multiple times. Some control programs may
already have no calls. Check eligibility from emitted code before using
a control as evidence of a retained call.

Run A B B A using the release compiler and verify assembled words,
typed entries, branch witnesses and returns against independent source
semantics. Recheck that A matches the original archived evidence.
Count actual executed instructions in the independent interpreter with
sufficient gas. Code-size and path comparisons under these policies
do not measure full application latency, prover throughput, or gas.

## Findings

The new default matched the earlier forced-inline machine image for
all **12 default assemblies** in the original workload. Numerical
Sierra still differs. Raw words, ordered hints, typed entry layouts
and offsets match. This includes all 26 entries per shared module and
the isolated mark and net callers at i16, i32, i64 and i128.

| Workload, same inputs per compiler | Pairs | Steps A | Steps B | RC cells each | Words A | Words B |
|---|---:|---:|---:|---:|---:|---:|
| Shared default | 79,560 | 2,250,196 | 2,120,810 | 298,355 | 17,281 | 16,999 |
| Shared never | 79,560 | 3,777,032 | 3,777,032 | 677,795 | 17,255 | 17,255 |
| Shared always | 79,560 | 2,120,810 | 2,120,810 | 298,355 | 16,999 | 16,999 |
| Isolated default | 6,120 | 266,774 | 202,080 | 27,679 | 4,000 | 3,796 |
| Isolated never | 6,120 | 1,030,192 | 1,030,192 | 217,399 | 3,924 | 3,924 |
| Isolated always | 6,120 | 202,080 | 202,080 | 27,679 | 3,796 | 3,796 |
| Additional probes | 21,420 | 1,075,188 | 979,460 | 92,875 | 14,631 | 14,369 |

The isolated default callers used **24.3% fewer instructions** over
the 765 input rows per caller. Across all transactions in the default
shared modules the change was 5.75%. Their other 22 transactions per
module were unchanged. These instruction totals include success and
failure paths through return in a standalone interpreter. They do not
measure transaction fees or compiler speed.

The i128 success input is `(100,3,7,-9,5,2,3,5,7,true)`.

| Case | Steps A → B | RC cells | Words A → B | Distinct calls reached A → B |
|---|---:|---:|---:|---:|
| mark | 36 → 26 | 2 | 618 → 593 | 1 → 0 |
| net | 44 → 33 | 4 | 718 → 692 | 1 → 0 |
| Caller logs first | 42 → 32 | 2 | 648 → 623 | 1 → 0 |
| Two uses | 57 → 36 | 2 | 650 → 611 | 2 → 0 |
| Helper logs | 43 → 43 | 2 | 668 → 668 | 1 → 1 |
| Helper can panic | 38 → 38 | 2 | 650 → 650 | 1 → 1 |
| Two MIN × MIN terms can overflow | 40 → 40 | 2 | 634 → 634 | 1 → 1 |
| Full-width factor | 211 → 211 | 41 | 775 → 775 | 4 → 4 |
| Twelve arithmetic operations | 39 → 39 | 2 | 670 → 670 | 1 → 1 |

## Assurance and scope

* 278,460 input pairs on 64 modules agreed with independently checked
  signed source operations, including 66,292 panics and 3,424 panics
  after writes. All 24,480 affected pairs improved. No executed case
  regressed and no RC value changed. The data includes several
  policies and repeated callers.
* The Lean gate replays the entire new default isolated roots from PC
  zero. It checks 112 symbolic paths, including both Boolean values,
  every signed direction, the success payloads, the four-field panic
  layout and the actual messages. Each multiplication uses the exact
  two factors. The accompanying theorems establish half-width product
  bounds, the unsigned subtotal argument and the signed guard equations.
  Eligibility, source mapping, parsing and correspondence between the
  restricted word model and the VM remain separate obligations.
* The challenge gate accepted 86 nonbinary witness traces and rejected
  372 deliberately wrong comparison traces on RC constraints. It also
  rejected 28 changes to operand selections, RC write order, panic
  messages or the branch selecting the price.
* Four recovered source widths and these helper sizes are a narrow
  sample. The i128 spread still emits two duplicated multiplications.
  Any change addressing them belongs to a separate comparison.

Run from the challenge root with Python 3.14.6 and Lean 4.36.0.

```sh
python3 rounds/latecheck/compare_late.py
python3 rounds/latecheck/challenge.py
python3 rounds/latecheck/whole.py
```

Append `--rebuild` to the first command to repeat A B B A using
release artifacts in `workspace/certified` at
af2058f56c179ff71c60c061ea736c0134499f9f and
`workspace/lateinline` at 4f3c798bef2334b0ac4aa55304fb4784889fb63e.
The original 36 module images must match the earlier ledgercheck
receipts. Capture machine was Apple M4 Max on macOS 15.3.1, Rust
1.97.1. Friendly Sierra labels were collected separately on each
build to identify the shared transaction entry order.

A second independent interleaved collection reproduced every artifact.
