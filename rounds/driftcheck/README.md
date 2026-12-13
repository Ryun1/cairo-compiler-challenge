# Signed monotone regions at the assembled boundary

Before measurements. Independently compare 7972960fe with the proposed
signed monotone region pass. Exercise addition and subtraction spines,
permuted or shared nonnegative terms and all four signed output widths
with a narrower unsigned term type. Include multiple unrestricted
occurrences, wrong signs, live prefixes, early observation, and
overflow returns as controls. Check zero, negative and extreme opening
balances and both early and late failures. Monitor gas-independent
semantics only and retain any worse step, RC or size result. Aim for
machine-checked arithmetic and exact symbolic path comparison for small
regions, plus real assembled-word execution on larger regions. The
original source and typed inputs are obligations of the harness.

## Results from 88ba4bae3

Across 52 changed standalone images, 16,097 words became 3,695.
These include all addition and subtraction spines, commuted and repeated
unsigned inputs and shared subtotals. All 24 controls preserved Sierra,
entries, words, CASM and hints exactly. Controls exercise a live
intermediate, a zero-triggered panic, a returned signed wrap/boolean
pair, duplicate unrestricted terms, negative terms and direction changes.

| Typed single entry | Words | Normal steps | Normal RC | First failure steps | Last failure steps |
|---|---:|---:|---:|---:|---:|
| i128 with 2 u64 terms | 103 → 64 | 14 → 11 | 2 → 1 | 21 → 21 | 24 → 21 |
| i128 with 8 u64 terms | 343 → 70 | 38 → 17 | 8 → 1 | 21 → 27 | 48 → 27 |
| i128 with 32 u64 terms | 1,303 → 94 | 134 → 41 | 32 → 1 | 21 → 51 | 144 → 51 |
| i16 with 32 u8 terms | 1,399 → 97 | 198 → 43 | 64 → 2 | 21 → 51 | 206 → 51 |

Credit and debit have the same counts at these lengths. Every original
failure position was exercised. Of 12,932 pairs in changed callers,
8,817 returned normally and 4,115 panicked. In 466 cases the candidate
took more steps, all failures. A failing first update now has to wait
for the subtotal. This makes the optimization potentially unsuitable
for some gas-sensitive paths. The table counts actual instructions
through return in the independent interpreter. It excludes setup,
network fees and proof time.

## Evidence

* Spine.lean reconstructs the complete emitted word sequences including
  jump displacements, AP padding, RC offsets, helper calls and messages.
  Its two parameterized layouts matched all 80 credit and debit images,
  including the 16- and 32-term cases.
* Receipts.lean connects the RC obligations for arbitrary field witnesses
  to the signed arithmetic model and the monotone spine theorem from
  drift. Only reached instructions need to have admissible witnesses.
  For any original stop and admissible condensed guard, the final value
  or failure direction agrees, given the typed pivot and subtotal bounds.
* The offline gate checks 652 symbolic paths in Lean using one explicit
  coordinate per argument. It covers every distinct candidate, all
  controls and all original regions through eight terms. This includes
  both guard directions, constrained hint probes, exact stack results
  and panic payloads, and the zero-dependent pause. Affine equations,
  bound checks, hint schemas and template checks are separate.
* Concrete execution covered 1,838 of 2,462 candidate instructions in
  changed cases. E.g. a negative-direction overflow cannot happen during
  an all-positive credit. Controls added 5,848 pairs. The gate rejected
  7,784 malformed witnesses on range constraints and caught a second
  pivot introduced in each of the 52 condensed callers.
* The Python source mapping, signed entry typing, template interpretation
  and symbolic decoder correspondence to the VM remain trusted. Neither
  general compiler verification nor gas equivalence is claimed.

Run `python3 rounds/driftcheck/check_drift.py` for offline verification.
Append `--rebuild` to repeat A B B A using `workspace/residual` and
`workspace/drift` with the pinned release artifacts. Measurements used
Apple M4 Max, macOS 15.3.1, Rust 1.97.1, Python 3.14.6 and Lean 4.36.0.
An independent second A B B A capture reproduced every artifact.

The extended replay `python3 rounds/driftcheck/long_paths.py` also
passed. It adds 392 Lean kernel evaluations of original 16- and
32-term paths. Each theorem starts from PC zero and covers a full
return, including each possible first high or low branch. Only the
generated theorem files are split to bound memory. Together the two
gates cover 1,044 symbolic paths including every original through 32
terms. A syntactic branch need not be reachable for typed arguments.
