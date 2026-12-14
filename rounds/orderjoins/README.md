# Preserve order facts across control-flow merges

Before measurement. Baseline 16cd0d6e5, the isolated integer-order
patch over the challenge pin. A later guard may hold regardless of
which earlier branch arrived at a join. In particular a selected
minimum is below both operands, a maximum above them, an ordered
pair stays ordered and a clamped value lies within the certified
bounds. Even when a fact has no single dominating witness, every
edge may prove it.

Translate comparisons back through parallel SSA remappings. Take the
weakest justified result over every incoming edge. Treat an unknown
edge as a failed query, preserve live arithmetic, enforce deterministic
budgets, and keep existing path proofs sound. Preserve exact tie
behavior, independent values, exceptional continuations and the cost
of the original operand evaluation. Do not clone or speculate effects.
Check all integer widths, signed extrema, equality, nested clipping,
price calculations, sorting, bad orders, ties, joins with missing
facts, effectful arms and hostile validity inputs. Include the
ordinary application and corelib suites. Check costs on large CFGs.
Retain slowdowns. Prove the join rule in Lean, check emitted code,
run an A/A control and a repeated interleaved ABBA comparison, and
keep the isolated change independently applicable. No VM changes.

## Result

Compare 16cd0d6e5 to 72e1ca677 on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1 and one Rayon thread. A/A and two release ABBA trials
agreed. Of 1,610 new cases, 937 used less estimated gas, 767 ran fewer
steps, 727 needed fewer range checks and 891 had fewer holes. No
increases. All thirteen earlier suites and 737 active core tests were
unchanged.

| Workload | Steps | Range checks | Estimated gas |
|---|---|---|---|
| 256 generated invoices | 12,586 → 10,282 | 1,793 → 1,025 | 1,386,790 → 1,102,630 |
| 256 via local dispatch | 37,090 → 34,777 | 4,640 → 3,869 | 4,466,190 → 4,180,920 |

The first invoice pilot needed 11,818 steps. A second legal intermediate
from the same edge let the planner establish the nested cap. In the
local contract, Sierra shrank from 560 to 402 words and CASM from 922
to 696. ABI, selectors and syscall counts matched, class hashes differed.
The small compiler sample went from ten guards to four and from 147
to 57 lines of CASM. The 12- and 72-deep nesting controls remained
unchanged. Branch sample CPU medians of 600.96 and 604.67 ms with
three of six cycles lower are inconclusive. See compile.json for the
full series, including regressions. No claim about prover time follows.

## Verification

79 scoped compiler and lowering release tests passed. Run
`python3 rounds/orderjoins/review.py` to check the stored receipts,
source continuity and the Lean arguments. [Instruction checks](../joinordercheck)
and [the independent runner](../userreplay) cover both symbolic
paths and real inputs. The compiler's SSA facts and the independent
decoder are outside the proof of the join rule.

Apply [guards.patch](../uporder/guards.patch) and joins.patch with
git am from 5972a12ed. This reproduced the exact compiler tree. Use
the setup in [uporder](../uporder), retaining the first and second
patches in workspace/uporder and workspace/orderjoins respectively.
Use `--baseline uporder --candidate orderjoins` for each generator
in review.py and uporder/corelib.py, both arms uporder for control,
and `--application` on language/examples.py. Use fresh paths for
contract.py and compile.py as in uporder.
