# Reuse of exact expressions and deletion of dead arithmetic

Before measurement. Compare af2058f56 (A) against 9bf354e35 (B).
An exact bounded operation with no observable output can be erased.
An already available product, sum or difference can be shared at the
same concrete type when the inputs have the same ordered SSA identity.
It is important to distinguish these from operations that only look
the same after lowering. A difference cannot be commuted and a value
calculated on just one path cannot be used on a sibling path.

Reassemble isolated spread helpers, shared transaction modules and new
cases with both compilers. Check emitted type/layout and operation
changes, signed results and representative aliasing, checked failures,
branch joins and log effects. Require the exact upper-bound panic for
unused but non-total computation. Perform A B B A without changing the
compiler trees. Report code growth and adverse paths. Use symbolic
word obligations on selected specialized helpers and straight-line
reuse cases, and an independent host oracle for concrete caller traces.
No universal purity, VM implementation or gas equivalence claim.

## Result

`images.json.gz` contains 64 new callers (16 shapes at four widths),
24 isolated helpers across three inlining policies and 12 shared modules.
Both captures of a given arm matched. The 36 previously reviewed A
modules also reproduced the archived latecheck sources and artifacts.

An independent decoder/interpreter compared 362,832 input pairs, including
67,565 failures and 22,524 logged calls, 5,472 of which failed after
logging. Results, panic payloads, log writes and range check traces agreed.
3,200 additional calls used a nonbinary branch witness. The aggregate
sample fell from 11,086,199 to 10,944,144 decoded instructions, with
1,632,253 range checks on either side. 81,791 pairs used fewer steps.
Summing each module once, 65,702 → 65,602 words. These counts weight
each generated case equally and cannot predict application throughput.

For the i128 spread and netting callers the first successful default
paths fell from 36 → 34 and 44 → 42 instructions. Forced inline gave
26 → 24 and 33 → 31. Never inline stayed at 428 and 436. The discarded
i128 computation in `dead` still cost 61 instructions and 12 range checks
for the whole caller on both sides.

All **6,615 slower pairs** were successful i128 returns in five modules.
Each of these also got larger. The step columns below describe success.

| Probe | A steps | B steps | A words | B words |
|---|---:|---:|---:|---:|
| repeat | 6 | 7 | 7 | 8 |
| swapped | 6 | 8 | 7 | 9 |
| sibling | 7 | 8 | 16 | 18 |
| halt | 9 | 10 | 35 | 36 |
| write | 15 | 16 | 62 | 63 |

A deferred product can write directly into the output cell in one step.
Sharing it forced an extra temporary before copying to the tuple.
`../reusecost` studies a separate change to the price heuristic.

## Recheck

Run from the challenge root with Python 3.14 and Lean 4.36.

```sh
python3 rounds/exactcheck/differential.py
python3 rounds/exactcheck/word_proof.py
python3 rounds/exactcheck/hazards.py
# Also rerun A B B A with the pinned release tools under workspace.
python3 rounds/exactcheck/differential.py --rebuild
```

Lean reduced 160 assembled caller paths (ten shapes, both Boolean
choices, four widths and two compilers), 16 called helper slices and
112 whole B roots with forced inlining. This compares symbolic outputs,
failure frames and log effects in the restricted word model reused from
latecheck. It trusts source selection, entry and hint binding, and
the correspondence of that model with the VM. Other paths have concrete
evidence only. Sixteen word edits covering subtraction order, aliasing,
sibling selection and an overflow threshold were detected.
The host was an Apple M4 Max running macOS 15.3.1. These are instruction
and word counts without gas instrumentation or timing claims.
