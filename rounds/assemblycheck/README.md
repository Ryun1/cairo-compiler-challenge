# Integration replay against isolated machine-code evidence

Before measurement. Compile previously certified callers with the
upcoming integrated compiler containing drift and subsequent memory and
byte changes. Include typed signed parameters, returns, linear and
product cancellation, signed endpoints, residual reconstruction and
monotone regions. Compare the same inputs against the retained
isolated candidates and repeat. For each result bind entry offsets,
typed signatures, actual words and ordered hints. A strict match can
reuse an earlier word-level certificate. For changes, retain distinct
artifacts and investigate semantic or footprint differences independently.
Do not classify a changed optimizer or new ABI as correct based only
on an impact count. No claim about the entire compiler follows from this
regression sweep.

## Integrated replay

The compiler is af2058f56c179ff71c60c061ea736c0134499f9f.
Run `python3 rounds/assemblycheck/crosscheck.py` from the challenge root
to verify the comparison and replay the saved programs. Add `--rebuild`
to repeat collection with the pinned release binaries and libraries
in `workspace/certified`.

A reassembles the retained Sierra from 13 isolated candidate receipts.
B compiles the corresponding source with the integrated compiler and
assembles it. Each assembly uses the CLI and the gas-checked library
sidecar. A B B A reproduced the same two digests in both directions on
an Apple M4 Max, macOS 15.3.1 with Rust 1.97.1 and Python 3.14.6. A is
an archived output comparison across several development revisions.
It does not rebuild 13 earlier compilers. All retained words, hints
and CASM reassembled exactly. The rerun recovered entry offsets for
260 records where previous evidence did not store the table.

The 631 comparisons span 565 distinct source texts and 566 pairs of
filename and text. An earlier suite can recur as a later pass's control.
For 495 named compilation units the saved comparison is a reference
into an earlier image and a reversible renaming of declared global IDs.
The other 71 store their complete integrated artifacts.

| Relative to each isolated candidate | Comparisons | Input pairs | Panics | Steps before | Steps after | RC before | RC after |
|---|---:|---:|---:|---:|---:|---:|---:|
| Only global IDs changed | 533 | 14,227 | 2,348 | 239,240 | 239,240 | 25,761 | 25,761 |
| Machine image changed | 98 | 152,201 | 13,598 | 4,188,052 | 3,532,390 | 547,923 | 267,875 |

Each renumbered program has identical CASM text, words, ordered hints,
entry offsets and recursively expanded typed signatures. Only a bijection
on declared numeric IDs is allowed. Even newlines and local SSA/branch
numbers must match after applying the mapping. All 74 endpoint, 72
residual and 76 monotone-region images are in this group.

Changes are concentrated in older arithmetic cases now reached by the
specialization, cancellation and endpoint passes.

| Family | Changed images | Fewer words in each |
|---|---:|---:|
| Signed intervals | 12 | 31–35 |
| Signed multiplication | 4 | 34–155 |
| Wide product and tail | 22 | 31–155 |
| Signed parameters and boundaries | 14 | 31–192 |
| Linear identities | 3 | 38–69 |
| Quadratic identities | 43 | 22–63 |

All 166,428 paired executions agreed on source-visible result types,
return fields, first panic data and log segments. They include 580
logged outcomes. An additional 303,779 single executions used the
nonzero field value P−1 in place of a true comparison witness where
hints were present. No input regressed in steps or RC cells.
The earlier machine-image certificates remain applicable to unchanged
words under the same calling conventions. Changed images have
differential evidence here and must be considered separately from
the earlier proofs.

The input set deliberately samples changed cases more densely, using
the product of endpoint values for small arities. It also includes
duplicate histories and first-failure cases. Counts are totals from
the independent instruction interpreter for this regression corpus,
with no adjustment for reachability in an application. No consumer
speedup, gas equivalence or STWO timing follows from them. The two
arms share the backend and the replay interpreter. A common error
could survive both arms. The adjacent ledgercheck suite supplies an
independent source oracle for a different set of mixed transactions.
