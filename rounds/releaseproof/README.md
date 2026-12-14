# Replay arithmetic validation on the integrated compiler

Before capture. Recompile the unmodified pinned Staking project, Billing
workload and 70 balance functions at Equinox
`c8dca1b63e233152403504109340fd9989e9f4c2`. Reuse the earlier
[Staking](../stakeproof), [Billing](../settleproof) and
[balance](../balanceproof) evidence and judges read-only. Test whether
each earlier certificate can be re-established against the actual
integrated words and hints, including moved functions, call displacements
and table changes. Record any change in processing or scope and keep
failed or unsupported cases visible. Compare hashes to a separately
produced class receipt when available. Do not infer upstream adoption,
end-to-end execution or speed improvements from this validation.

Independently extract the source-facing entry, call graph, Sierra
signature and type shapes of selected functions. Bind optimized
arithmetic to the actual emitted kernels with the earlier typed and
fresh-memory boundaries. Separate static reachability from actual
execution, and kernel-level validation from extraction and trusted
instruction semantics. Include direct negative checks that fail even
without a receipt hash. Keep captures reproducible with available local
tools and a minimal offline review command.

## Inspect and reproduce

Run `python3 rounds/releaseproof/verify.py` from the challenge root
with Python and Lean 4.36.0. No compiler checkout or external data is
needed for this review. Use `--emit /tmp/Equinox` with a new directory
to inspect the generated modules instead.

[The capture](integrated.json.gz) has SHA-256
`49b85ebace60aa4a4f241c73bc37e48f9b4f24b1960711445db4d9b20b8be4bd`.
It includes both complete classes and the 70 standalone functions.
For independent recapture run
`python3 rounds/releaseproof/snapshot.py /tmp/equinox-fresh.json.gz`.
This requires the pinned release binaries, their library dependencies,
and the clean dependency checkouts installed by the Staking benchmark.
Capture links read-only sidecars without rebuilding either compiler.
Both runs of each case must agree and the regenerated content must
match the archive. Local host or sidecar build metadata may vary.

The export includes the Sierra signature table and generic type shapes
as well as each class, segment lengths, call sites, division references
and all hints. [locate.py](locate.py) verifies the complete segment
table and checks every recorded call against the actual relative-call
word and target. It selects the named external selector, searches for
a static path to the arithmetic helper and takes the transitive closure
of the helper's calls. [Route](Route.lean) checks each selected hop,
parameter and return structures, and the total widths of the live
frame, including zero-width records. It rejects altered call offsets
and wrong parameter types. The Python extraction, the supplied ABI
names and type interpretation remain trusted.

## Results

| Integrated output | Scope of direct arithmetic certificate | Comparison |
| --- | --- | --- |
| Staking, 71,379 words | 243 words, 14 hints, six variable divisions | The class grew by 63 words relative to the 71,316-word weighting capture. The selected words, positions and hints survived intact. |
| Billing, 1,427 words | 305 words, 13 hints, three variable and two fixed divisions | The complete class hash matches the isolated Billing result. |
| 70 standalone balances | 48 fused functions, 3,075 words, 153 hints | All 70 match the isolated balanceform compilation in Sierra, CASM text, words and hints. |

For Staking, the recorded selector reaches function 392 through
31 → 122 → 256 → 360 → 392. The typed frame has RC followed by four
one-cell unsigned wrappers and an intervening zero-cell record. For
Billing the path is 1 → 9. Its frame has RC, gas, a two-cell span
and two balance limbs. Both targets retain their original positions
at 69,572 and 980. No relocation was needed in either measured image.
A future change in placements is rejected until explicitly reviewed.
The Staking class hash matches the separately captured
[full-ratio project](../regions/fullratio/project.json) and Billing
matches the [dispatcher study](../regions/linerates/billing.json).

The proof is rebuilt from the integrated data. The earlier arithmetic
scope and assumptions apply unchanged. Static paths establish the
presence of the calls and their targets. They do not prove that all
intervening branches execute or that the contract dispatch, storage,
external calls or proof system are correct. The 22 non-fused standalone
functions receive exact artifact comparison only in this review.
Staking exposes a further six bounded divisions in function 396 outside
the selected weighting closure. They are included in the capture
and excluded from the weighting theorem.
