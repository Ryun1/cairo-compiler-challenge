# Finish specializing small mathematical helpers

Before measurement. The independent ledgercheck workload shows
a call left in place for a spread helper after its arguments have
become narrow. Investigate whether this happens because the original
inlining decision knew less than the later witness propagation.
Reconsider only a bounded straight-line body with explicit execution
and type checks. Preserve never-inline and other compiler controls,
coupon behavior, recursion safety, diagnostics and original SSA scope.
Do not move any panic, memory operation, user call or effect. Reject
large or uncertain cases. Test helpers returning tuples and individual
scalars, multiple calls, unbounded arithmetic and reference inputs.

Use af2058f56 as the isolated comparison. Compare actual emitted
words, steps, range checks, gas and holes under the original default
against the candidate default and against hand inlining. Include
deployed-class and whole-program controls to test for excessive
duplication. Treat a larger image or caller-side regression as an
adverse result even if isolated helper execution looks promising.

## Results

Compare af2058f56c179ff71c60c061ea736c0134499f9f to
4f3c798bef2334b0ac4aa55304fb4784889fb63e on Apple M4 Max,
macOS 15.3.1, Rust 1.97.1, release and one Rayon worker.
143 release library tests and scoped Clippy passed.

A/A tied. Two complete ABBA captures matched. Of 991 helper and
caller cases, 198 used fewer steps and less estimated gas. Range
checks and holes stayed fixed. No resource increased. Eleven other
suites and a separate 738-test core comparison tied. For a loop
of 256 settlements, steps fell 17,194 → 14,378 and estimated gas
2,072,650 → 1,791,050. The helper returns a tuple and only its
balance is needed by this caller.

Across 15 classes, CASM shrank by 24 words for the three default
settlement contracts. At i128 it fell from 607 to 583, matching
forced inlining. The explicit never-inline version stayed at 1,048.
All other class sizes tied. See latecheck for the independent
comparison, including callable modules, explicit panics, storage,
logged outcomes and symbolic checks of emitted code.

## Reproduction

Run `python3 rounds/lateinline/review.py` to check the Lean
renaming and splice model, source digests, releases, class and
resource receipts. With workspace/certified and workspace/lateinline
at the pinned revisions, run work.py or each listed PROBES source
with a new output and `--baseline certified --candidate lateinline`,
adding `--application` for language/examples.py. Use certified on
both sides of the control, and flow/core.py with the same flags
for corelib. To reproduce the contract compilation, pass contracts.py
the two directory names, the two corresponding full commits and a
fresh output filename. Use the original release dependencies.
