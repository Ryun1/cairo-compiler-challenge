# Sparse fixed-field projections from one immutable span

Recorded before implementation. Use the contiguous read candidate from
`rounds/windows` as the paired baseline. A list of indices succeeds
exactly when its largest index is in range. A single checked multi-pop
can then bind only the requested snapshots, including nonzero first
indices, gaps and permutations. Choose it only for bounded aggregate
widths, small static indices, one source, no intervening effects,
identical immediate failure continuation and no aliases of the boxes.
Equivalent typed projections can be inexpensive even when indices
are far apart if unused elements never materialize in CASM.

Compare baseline and proposed release tools under normal metering.
Include hidden prefix and suffix cells, projected order, sparse multiword
elements, truncation before each requested index, empty inputs, distinct
errors, dynamic ownership and rollback. Check actual dispatched records,
class metadata and unchanged control cases. Independently reassemble
and symbolically validate the selected code, then check the parameterized
equivalence rule in Lean. Report the empty-input range-check tradeoff
if index zero is the first source read. Reject size policies without
evidence of benefit or that expose a safety issue.

## Paired decision

A is `f714c16661c61e02f63b6b7bb16c77a90333f776` (windows), B is
`6156236fce17573b19b92b2a6496ed9fb34ec122` (projections). The default
pass can now select arbitrary constant fields in one original immutable
span. Every selected read must use the same element and snapshot, and
every miss must jump to an identical continuation with no work or
arguments. The initial constant may precede the unpack of the source.
Interior blocks contain only the next private constant, or no statements
for a zero-index pop with a dead residual. All boxes must be opened
exactly once in the final success block. The planner considers at least
three distinct fields, at most 16 slots through the largest requested
index, at most 64 cells in total. Overlapping candidates share the
same block of unboxes. The longest such candidate wins.

Unpacking in increasing slot order binds the original snapshots by
their indices. Unselected snapshots are dead. None of the retained
sparse probes materialize the missing slots, even the 64-cell boundary
with only 12 selected cells.

## Measurements

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0
and Python 3.14.6. Concurrent jobs preclude elapsed-time comparisons.
The ordinary release CLI and generated class dispatcher execute the
same typed tests with setup, assertions and return decoding included.
These are synthetic applications, with no network, storage or proving
time measurement. The reader selects the five fields at positions
5, 7, 2, 3 and 4 to validate amounts, fees and expiration. The route
projection reads indices 0, 6, 1 and 7 with panicking `.at()` syntax.

| Case | Steps | Estimated gas | Range checks | Memory holes |
|---|---:|---:|---:|---:|
| Quote totals, 256 rows | 34,149 → 26,213 | 3,769,650 → 2,929,970 | 4,996 → 3,972 | 514 → 514 |
| Expired, 256 rows | 33,121 → 25,185 | 3,631,010 → 2,791,330 | 4,484 → 3,460 | 514 → 514 |
| Truncated last row | 34,074 → 26,160 | 3,763,620 → 2,923,940 | 4,984 → 3,963 | 535 → 514 |
| Selected routes | 29,430 → 24,566 | 3,368,940 → 2,897,900 | 3,526 → 3,014 | 1,283 → 2,051 |
| Dispatcher, quote totals | 65,009 → 57,073 | 7,061,720 → 6,222,040 | 7,055 → 6,031 | 1,288 → 1,288 |
| Dispatcher, selected routes | 63,872 → 59,008 | 7,026,990 → 6,555,950 | 5,711 → 5,199 | 2,308 → 3,076 |
| Dispatcher, empty quote | 167 → 165 | 83,120 → 79,840 | 9 → 9 | 43 → 17 |

AAAA and both ABBA sequences agree per revision. Across all 135 cases,
87 improve steps, 50 improve range checks, 88 improve gas and 56
improve holes. No gas estimate increases. One empty input to a
zero-first projection costs one extra step and check. Holes rise
by three on the discontinuous control and by three per record on
each routes test. All other increases are rejected by the checker.
The class's three external selectors and full ABI match. Sierra length
shrinks 739 → 703 and CASM bytecode 1,520 → 1,383 words.

The 105 typed projection cases cover singleton, two-slot, contiguous,
repeated, reversed, sparse and offset forms. They include empty,
longer, exact, and below/at every index in each access order with
hidden backing words on both sides. Inputs over 64 cells or beyond
the sixteenth slot are explicit unchanged controls. No language-level
assertion is relaxed. `guards.cairo` is read from the predecessor
unchanged. Its discontinuous control now benefits. Every other guard
retains the predecessor's counters.

## Validation scope

The independent `Projection.lean` model checks order and size with
arbitrary typed inputs and continuations. `Sparse.lean` connects the
submitted machine-code paths to the precise domain of successful and
failing source indices. It uses the contiguous pass's symbolic evaluator
and Cairo field bounds and proves that the first failed access is
equivalent to an insufficient maximum prefix. Hypotheses are distinct
selected indices, positive element width and typed cell counts below
2^128. There is no 32-bit bound on the original snapshot.

The proof driver checks 45 generic obligations, including dependencies,
and 32 emitted paths for the five concrete readers. The 22 baseline
paths include early failure paths that a dishonest hint might attempt.
The proofs characterize which paths are actually feasible. Independent
reassembly also checks the panicking reader and the two controls.
All 1,124 machine word and 34 hint-record mutations are rejected.
Removing any one of the four required capabilities reproduces the
predecessor's corresponding rollback. The four-pop control, previously
optimized contiguous read and panic helpers agree word for word.
The Lean model and captured probes do not verify the Rust matcher or
the full Cairo VM. The normal sufficient-gas comparison leaves gas
observations and out-of-gas thresholds outside the equivalence claim.

## Reproduction

The 119 lowering tests, workspace formatting and lowering clippy passed.
The 59 language examples, 87 Starknet tests and 738 enabled corelib tests
preserved every tracked counter relative to A. Three print tests are
ignored by the corelib suite. These controls check stability outside the
projection workloads. They offer no independent evidence of prevalence.

Run `python3 rounds/projections/check.py` to check the receipts, replay
the proofs and run corruptions. With the two release trees available,
`--rebuild --focus` additionally rebuilds the captures and reruns both
focused arms. The generation commands require fresh output paths.

```sh
# In each pinned checkout under workspace/elisionrun
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/projections/projection.py A rounds/projections/emitted-A.json
python3 rounds/projections/projection.py B rounds/projections/emitted-B.json
python3 rounds/projections/projection.py results rounds/projections/results.json
python3 rounds/language/examples.py rounds/projections/language.json --application \
  --baseline elisionrun/windows --candidate elisionrun/projections
python3 rounds/flow/core.py rounds/projections/core.json \
  --baseline elisionrun/windows --candidate elisionrun/projections
python3 rounds/projections/check.py --rebuild --focus
```
