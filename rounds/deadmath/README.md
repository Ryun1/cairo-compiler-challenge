# Reuse and discard exact arithmetic in the compiler

Before measurement. The emitted spread helper in ledgercheck contains
duplicate products and unused upcasts. A bound can prove a particular
instruction free of overflow. It cannot show an unrelated checked
calculation to be unobservable. Use one shared classification of
lossless upcasts and exact bounded addition, subtraction and product.
Eliminate pure arithmetic only when no output is live and each input
can be dropped, or when exactly the same concrete function and operands
have already produced a copyable result. Require the defining invocation
and every replacement to be in scope. Never speculate a new instruction.
Initially restrict reuse to one basic block to bound compile memory and
avoid extending lifetimes into other branches.

Baseline af2058f56. Compare the application helpers, dropped results,
repeated expressions, live aliases and changes in evaluation order,
including division, mixed operands and deliberately observed early
failures. Measure non-crypto scalar and loop code, core, deployment,
signature, sizes and class outputs as well. Record negative changes,
especially spills and compile memory on large contracts. Check the
rewrite, source effects and actual emitted code separately.

## Phase order

The first one-way screen (early.patch and early.json) improved gas
in 256 cases but regressed 102. A previously removed signed addition
check came back inside the spread helper after eliminating expressions
in the first reordering passes. For 256 settlements, steps rose from
17,194 to 18,730 and range checks from 1,025 to 1,281. An upcast
that is dead for execution may still serve as a typed witness for
cancellation. Preserve them through arithmetic reasoning. Test pruning
at the last existing reordering step, keeping the reuse strategy fixed
to isolate the phase order. Compare both the helper and the code of
the caller on the same inputs.

## Later cleanup and independent counterexamples

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, release with one Rayon
worker, compare af2058f56c179ff71c60c061ea736c0134499f9f to
9bf354e35bfa68901568ce537cefba3433f3b337. Scoped Clippy and
143 compiler and lowering release tests passed.

A/A tied and two ABBA cycles matched exactly. In the same 991 cases
as the one-way screen, 358 used fewer steps and less gas with no
increase. The 256-item loop used 17,194 → 16,682 steps and
2,072,650 → 2,021,450 estimated gas. Five other suites improved
in 608 gas observations combined. Six suites including ordinary
applications tied. Three core tests used fewer steps and less gas.
No counter increased within these controls. The i128 settlement
class shrank from 607 to 605 CASM words.

Independent testing in exactcheck found an important cost problem.
Returning four copies of a full-width product can require an
extra temporary where emitting all four products directly was
cheaper. Across the independent corpus 6,615 of 362,832 pairs took
more steps. This version is **excluded from the combined candidate**.
See reusecost for the follow-up. No claim of universal profitability
or aggregate compiler-memory reduction is made.

The deployment and signature controls include raw runs against
f8bc09b8f. Use the certified receipts with their common reference
to isolate this change. ERC20 and storage classes tied in size.
SHA-256 changed 35,531 → 35,527 words and BLAKE2s 36,020 → 36,013.
SHA-256 validation used 37 fewer steps but 25 more holes. Across
both signature suites, 12 cases gained holes, with a maximum of 78.
No steps or gas increased there.

## Replay

Run `python3 rounds/deadmath/review.py` to check the earlier patch
digest, model, interleaved runs, deployment inputs, ABIs and resource
claims. Use the lateinline reproduction instructions with the deadmath
candidate name and pin, retaining the same work.py and contracts.py.
Use link.py with a fresh output and the original release dependencies
before invoking flow/classes.py and flow/signature.py with new output
filenames and `--candidate deadmath`. The early patch is a separate
one-way probe against certified. The late model covers exact expression
semantics and retained contexts, with cost tested independently.
