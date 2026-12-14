# Check comparison elimination after translated arithmetic

Before measurement. Compare 172685f8e95b18e93fcb2f56ea1741b6d0eaebe6
against workspace/translated. Expect order propagation only on two exact
checked success paths, using a common operand for reverse cancellation.
Retain original failure order and payloads. Independent or opposite bases,
one wrapped operand and one weak tie must not acquire a strict comparison.
Check all ten signed and unsigned integer types from 8 through 128 bits,
extrema, reordered terms, opposite operations and a multi-row workload.

Use the same baseline VM for both Sierra artifacts, preserve interleaved
A B B A release captures, compare typed results and full panic outputs
to an independent host arithmetic oracle. Aim for a reusable symbolic
checker of emitted arithmetic paths with explicit rejection of unsupported
patterns. Preserve adverse outcomes. Report instructions, builtins, holes
and gas only where actually measured. No end-to-end proving claim.

## Scope of the evidence

The source generator and host oracle in `laws.py` describe seventeen
cases for each of the ten widths. The generated programs return both
live results and keep the original ordering of checks. They include
forward addition and subtraction, strict and weak order, two
simultaneous input facts, reverse cancellation, explicit first and
second failure labels, an individual wrapped operand, independent
bases, opposite operation signs, equal operands and a shared value
appearing on opposite sides of subtraction. Caller data include all
four-tuples of four boundary values per type plus seeded samples.

The independent `schedule.cairo` workload returns every absolute
interval and the total occupied time. Cases cover empty input,
adjacent intervals, malformed offsets, early and late overlap,
arithmetic overflow and competing failure conditions. The runner
reads returned array contents from VM memory. The host oracle
computes occupied time from offsets, independently of the generated
absolute intervals. Schedule is evaluated concretely only.

### What the symbolic checker does

- `linear_sierra.py` follows numeric Sierra, using named output to
  resolve public entry points. Each instruction consumes its input
  variables. The evaluator follows the actual targets, binds the
  declared outputs, carries wrapped values separately from in-range
  values, and interprets tuple construction and tag selection. It
  follows the calls producing panic arrays and reads the literal
  payloads. It rejects unsupported operations and backward branches.
- `prove_translated.py` separately translates the source description
  and recovers a symbolic result from each release image. Lean checks
  the equality of both equations for all typed inputs, including ties,
  overflows, underflows and failures that depend on preceding success.
  One proof can cover multiple widths when the corresponding symbolic
  equations are identical. The integer domain is parameterized by
  signed or unsigned bounds. Core panic labels retain the operation
  and direction after checking their exact type prefix in Python.
  `Arithmetic.lean` proves that a single-width correction for an
  out-of-range sum or difference equals signed or unsigned modulo
  reduction into the original interval.
- `adverse_translated.py` changes candidate numeric Sierra in memory.
  It swaps the two fields of a live pair, interchanges the first and
  second panic messages and reverses comparisons on the wrapped,
  opposite-operation and independent-base cases. The negative checks
  require an actual semantic difference at a well-typed input. The
  optional VM step requires the edited Sierra still to execute.

The trusted boundary includes the fixture generator, source-to-formula
translation, mapping from numeric Sierra to the symbolic integer
semantics, type and helper decoding, and correctness of the ordinary
Sierra primitives. The proofs check the generated equations. The VM
and assembler are tested separately. The checker does not prove CASM
or VM correctness, verify arbitrary Sierra or certify the compiler.

## Symbolic results and a remaining opportunity

Candidate `4c02e13a8e3e4e784dbc555b6646dffab5b1f04a`. For 170
arithmetic methods on each release, Lean checked 54 distinct source
identities over 1,080 baseline and 970 candidate symbolic paths.
The counts include syntactically present branches even where a
known Boolean excludes one. All 50 altered Sierra cases produced
kernel-checked witnesses of non-equivalence and executed on the
common VM with the wrong observation at the given input.

100 methods shrank. The other 70 retained their word counts. For
example, an i128 checked credit pair with a common base went from
127 to 105 words. Both i128 reverse cancellation cases on strict or
weak comparison went from 125 to 103 words. The original success
and arithmetic failure handlers are still present.

`backright` has another opportunity. After checking two differences
`x = a - c` and `y = b - c`, the condition `x == y && a != b` is
impossible. The candidate folds the inner comparison. The i128
method goes from 128 to 119 words. However, the emitted `enum_init`
of true, `bool_not_impl` and `enum_match_v2` still lead to a
syntactically present panic branch. Following only the known Boolean
value leaves nine statements plus a four-statement panic helper
unvisited in each candidate module. The proof covers these statements
by expanding both arms and retaining the Boolean test. A later cleanup
could fold or propagate the constant and eliminate the remaining
handler. No such extra saving is claimed here.

## VM observations

The two release compilers and the shared baseline runner were each
sampled in A B B A order on Apple M4 Max, macOS 15.3.1, Rust 1.97.1
and Python 3.14.6. Both repeats matched exactly on each arm. All
46,240 arithmetic observations agreed with the independent oracle,
including 28,218 full panic messages. All 21 schedule queries agreed
as well, including 12 faults. The schedule module shrank from 314 to
282 words.

| Schedule input | VM steps A → B | RC A → B | Metered gas A → B | Holes, both |
| --- | ---: | ---: | ---: | ---: |
| Empty | 34 → 34 | 1 → 1 | 3,370 → 3,370 | 1 |
| 256 intervals | 11,810 → 11,042 | 2,049 → 1,793 | 1,324,330 → 1,229,610 | 1 |
| 1,024 intervals | 47,138 → 44,066 | 8,193 → 7,169 | 5,287,210 → 4,908,330 | 1 |
| Late overlap after 1,024 intervals | 47,168 → 44,093 | 8,198 → 7,173 | 5,293,070 → 4,913,820 | 1 |

The arithmetic methods have no gas builtin. 8,854 arithmetic calls
took fewer steps, 5,859 saved a range check and no call used more
range checks. **1,870 successful reverse additions took one more
step each.** These split evenly between backadd and tagged. Also,
1,635 successes in the forward cases had one to three extra holes.
These figures describe the targeted input distribution only.

For backadd_i128.8 with both addends at the signed minimum and base
zero, the original 17-step route includes an allocation pointer
increment of 11 at offset 45. The 18-step candidate instead executes
two increments, by 6 at offset 36 and by 1 at offset 47. This reduces
memory holes from 13 to 9 but adds an instruction. Both arms of the
remaining outer comparison return the same pair. Following constant
Boolean tags, the symbolic checker finds coincident continuations in
all ten widths of backadd, backsub, backright and tagged. These
observations motivate a follow-up experiment.

## Repeat

Run in the challenge root with Python 3.14 and Lean 4.36. The first
four commands check archived evidence without the compilers. The
replay script recomputes independent oracle values, validates the
stored transcripts and prints all family aggregates and schedule rows.

```sh
python3 rounds/translatedcheck/run_translated.py check
python3 rounds/translatedcheck/prove_translated.py
python3 rounds/translatedcheck/adverse_translated.py
python3 rounds/translatedcheck/residual.py
```

To reproduce from the clean release checkouts use the full release
libraries on both sides and keep the pins in `run_translated.py`.
The first step creates a separately linked VM from the baseline
release. Skip it if that exact runner is already cached. Capturing
again requires the new images to match the retained ones. The last
two commands require only the prepared runner and archived images.

```sh
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/ordermeet --runner-dir workspace/translatedcheckrun/vm
python3 rounds/translatedcheck/run_translated.py capture
python3 rounds/translatedcheck/run_translated.py live \
    --runner-dir workspace/translatedcheckrun/vm
python3 rounds/translatedcheck/adverse_translated.py \
    --runner-dir workspace/translatedcheckrun/vm
```
