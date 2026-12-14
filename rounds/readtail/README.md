# Fixed projection plus the remaining input

Recorded before implementation, against the selected unit-clip revision.
When an immutable projection reads through index N−1 and the caller
keeps `source.slice(N, source.len() - N)`, the same successful
multi-pop yields both the fields and the exact residual view. The
old subtraction hint is sensitive to oversized inputs. Preserve this
operation and both of its arms literally. Eliminate only the subsequent
slice check and read addresses, then prove identical cursor positions,
selected field order and early failure behavior. Test shorter and longer
clips, mixed snapshots, partial and malformed records, distinct panic
sites, capability rollback, stateful cursors, 1–4 cell elements, and
realistic repeated parsing through ordinary metered execution. Reject
any rewrite that changes early termination, panic payloads or field
visibility. Check all resource increases, generated classes and paired
broad suites, with independent Lean and bytecode replay.

## Decision

A is `ad4be781ec66670633363bd35f61200a09a2041c` (unitclip).
B is `a618defeea0633368b040768d6aa78e107de6df8` (readtail).
This extends the sparse prefix pass under its existing default
capabilities. When it recognizes the exact tail it also admits
one or two selected fields. All reads must share the same immediate
miss continuation, the successor blocks must have unique predecessors
and the leading unboxes must belong to the complete success path.
Only one array, an exact length calculation, a matching constant
and the existing checked subtraction can establish the cut. The
matcher uses its original successful edge and keeps the underflow
arm. It replaces only the final slice with the multi-pop's residual.

## Metered results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0
and Python 3.14.6 with concurrent jobs. Pilot, AAAA and two ABBA pairs
agree. The sample quote stream uses a reference parameter to advance
its input after validating the selected fields. The route projection
returns the selected fields and the remaining span as a pair. The
contract and handwritten tests execute ordinary Cairo, including
setup, assertions, Serde and the local library dispatcher. These are
synthetic applications. No host timing or prover performance claim
follows from these counts.

| Workload | Steps | Estimated gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| Quote totals, 256 rows | 35,429 → 25,957 | 4,034,610 → 3,125,810 | 4,996 → 3,716 | 2,434 → 3,714 |
| Expired, 256 rows | 34,529 → 25,057 | 3,915,170 → 3,006,370 | 4,484 → 3,204 | 3,074 → 4,354 |
| Truncated final row | 35,353 → 25,910 | 4,029,820 → 3,121,020 | 4,984 → 3,708 | 2,464 → 3,718 |
| Route selection | 29,110 → 22,710 | 3,388,140 → 2,719,980 | 3,526 → 2,758 | 1,795 → 2,307 |
| Short mutable cursor | 1,021 → 939 | 112,480 → 101,830 | 76 → 65 | 44 → 33 |
| Dispatcher, totals | 66,289 → 56,817 | 7,326,680 → 6,417,880 | 7,055 → 5,775 | 3,208 → 4,488 |
| Dispatcher, routes | 63,552 → 57,152 | 7,046,190 → 6,378,030 | 5,711 → 4,943 | 2,820 → 3,332 |
| Dispatcher, empty input | 171 → 170 | 85,360 → 81,810 | 9 → 9 | 56 → 30 |

Across 136 focused cases, steps improve in 99, estimated gas in 101,
range checks in 59, holes in 65. No gas estimate increases. There
are two cases with two additional steps and one additional check
each, both empty inputs that probe zero first. Holes increase in
36 cases, including five more per successful quote and two more
per selected route. With larger inputs that overhead scales linearly.
No change to the ABI or three selectors. Class length decreases
755 → 707 in Sierra and 1,571 → 1,380 words in CASM.

The 105 typed cases include hidden backing values, permuted and
discontinuous projections, u256 and tuples up to 64 cells wide.
The over-budget, repeated and one-field optional probes are unchanged.
The single-field panicking probe in `trial.cairo` does match. Its
failed read jumps to a shared target. Eleven of the twelve hostile
controls remain unchanged. The twelfth confirms a retained alias
and the original cursor on failure after a previous success.

## Validation scope

`Cursor.lean` uses the verified sparse projection rule and an
arbitrary checked-subtraction guard with separate continuations.
The proof shows that the new view starts at the first unconsumed
cell and ends at the original end. It assumes valid typed spans,
positive representation widths, distinct projections and fewer than
2^128 cells. It does not require fewer than 2^32 elements. The
subtraction hint compares its computed difference with 2^32 in
both programs. The source can reject an oversized span even where
the mathematical subtraction is defined. B retains that behavior.

`Paths.lean` symbolically runs the emitted code of four projected
readers in both releases. It checks empty and nonempty spans, the
operand of the subtraction hint, full return values, selection order,
endpoints and every check up to a return or an infeasible panic call.
Thirty-six concrete paths and 69 generic and dependency obligations
pass the kernel. The rejected alternatives are checked algebraically
over the field. Calls beyond an infeasible check are outside the
interpreter. Reassembly covers the full captures, including the
panicking and mutable-cursor probes. The checker rejects each of
2,056 individual machine-word and 60 hint mutations and verifies
rollback under four individual capability denials.

This scope leaves the Rust matcher and complete VM unverified.
Execution comparisons require sufficient gas and exclude explicit
observations of resource accounting.

## Reproduction

The 121 lowering tests, workspace formatting and lowering clippy passed.
The 59 unchanged language examples, 87 Starknet tests and 738 active
corelib tests showed no change in the tracked counters. Three existing
print tests remain ignored. These controls check unrelated regressions.

`python3 rounds/readtail/check.py` verifies the receipts and proofs.
Use `--rebuild --focus` to relink and rerun the focused arms at their
pinned release trees. Use fresh output paths when regenerating.

```sh
# In each pinned checkout
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/readtail/benchmark.py A rounds/readtail/emitted-A.json
python3 rounds/readtail/benchmark.py B rounds/readtail/emitted-B.json
python3 rounds/readtail/benchmark.py results rounds/readtail/results.json
python3 rounds/language/examples.py rounds/readtail/language.json --application \
  --baseline elisionrun/unitclip --candidate elisionrun/readtail
python3 rounds/flow/core.py rounds/readtail/core.json \
  --baseline elisionrun/unitclip --candidate elisionrun/readtail
python3 rounds/readtail/check.py --rebuild --focus
```
