# Group eligibility by the span operation

## Before measuring

On c4c01eb97, a ByteSpan loop with a second unrelated Span still groups.
Its header advances ByteSpanIter. The other argument merely supplies
a loop-invariant length. Duplicated exits from arbitrary iterators can
leave sizeable AP gaps. Check that the opt-in pass requires the matched
header to consume a real core span operation on a parameter. Include
the indexed case only for length and access on the same span and index.
Reject unrelated span data, independently advanced iterators and
unrecognized headers. Keep the earlier gas and termination guards.
Require unchanged Single behavior and identical application assertions,
including tests with early exits. Record collateral changes in the broader
collection suite even when unfavorable. Compare release VM counters
interleaved on the same machine. No proving or throughput claim.

## First result at a564b1231

The parent revision failed the new ByteSpan assertion, duplicating
the byte advance twice under Pair. The guard checks the actual core
implementation and branch result. It allows matched span iterator
advances, front/back pops, and the canonical indexed access. Existing
tail, destructor and gas gates remain in force.

The release capture uses Apple M4 Max (14 logical cores), Rust 1.97.1,
A/B/B/A independently for each policy, with A fixed at c4c01eb97.
All 120 examples pass in each arm. Single is unchanged. In Pair and
Quad the mixed iterator counters now match Single for all 12 lengths.
All ten standalone lowered, Sierra and CASM captures also match the
[prior assurance receipt](../README.md) in every policy.

| Quad | Metric | Prior | Guard |
|---|---|---:|---:|
| ByteSpan + captured span, 96 bytes | Memory holes | 5095 | 478 |
| | Steps | 9600 | 10767 |
| | Estimated gas | 1163850 | 1239840 |
| ByteSpan + captured span, 512 bytes | Memory holes | 25861 | 2155 |
| | Steps | 50774 | 56951 |
| | Estimated gas | 6096510 | 6504450 |
| 12 mixed iterator examples | Sierra statements | 3997 | 3210 |
| 108 collection examples | Sierra statements | 53525 | 53166 |
| 96 deserialized records | Steps | 5253 | 5976 |
| | Estimated gas | 562780 | 640270 |

The more conservative eligibility rule reduces memory holes and emitted
code size, while restoring the larger per-iteration steps and gas on
the excluded loops. Seven of the 108 existing examples also change in
each grouped policy, all related to deserialization. Indexed, for and
front-pop loops retain their counters. The results are VM measurements
and static statement counts only.

## Replay

Use the two clean release checkouts at `workspace/batching` and
`workspace/cursor` and the same [driver](../../batching/execute.rs)
linked against each. The first command reviews the existing data.
Run from the challenge root.

```sh
python3 rounds/groupcheck/cursor/audit.py
python3 rounds/flow/link.py workspace/batching workspace/batchrun/driver ../batching/execute.rs
python3 rounds/flow/link.py workspace/cursor workspace/cursorrun/driver ../batching/execute.rs
python3 rounds/groupcheck/cursor/run.py workspace/cursorrun/fresh.json
python3 rounds/groupcheck/cursor/identity.py
```
