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

Use c4c01eb97 at `workspace/batching` and d04323296 at
`workspace/cursor` with the same [driver](../../batching/execute.rs)
linked against each. The first command reviews the existing data.
Run from the challenge root. To reproduce the initial result separately,
use a564b1231 as the cursor checkout, relink the driver and pass `initial`
to `identity.py`.

```sh
python3 rounds/groupcheck/cursor/audit.py
mkdir -p workspace/batchrun workspace/cursorrun
python3 rounds/flow/link.py workspace/batching workspace/batchrun/driver ../batching/execute.rs
python3 rounds/flow/link.py workspace/cursor workspace/cursorrun/driver ../batching/execute.rs
python3 rounds/groupcheck/cursor/run.py workspace/cursorrun/fresh.json
python3 rounds/groupcheck/cursor/identity.py
```

## Follow-up hypothesis

Allow a loop headed by `!xs.is_empty()` when the true arm starts
with the core Serde trait deserializing that same span by reference.
Require the match to consume that condition and reject mismatched
span receivers. This should restore the seven deserialization cases
without affecting any original collection example relative to c4c01eb97.
Retain the byte-loop fallback and its resource tradeoff. Repeat the
same tests, release comparison and standalone artifact checks.

## Final result at d04323296

The final revision uses the semantic identity of the core Serde trait
so derived implementations work, while requiring the guarded span
itself as the input. This is an eligibility test. It does not establish
progress or the gas independence of an arbitrary user-defined Serde
implementation.

[The second A/B/B/A capture](parser.json) compares c4c01eb97 directly
with d04323296 on the same machine. The mixed byte cases match the
first guard, including its step and gas increases. All 108 original
collection examples now match the original c4c01eb97 counters at every
policy, including the seven affected deserialization examples.
For records at 96 elements under Quad the 5976-step intermediate result
returns to 5253. Quad's original 53525 statements are also restored.

| Policy | Original suite statements in both arms | Mixed statements before | Mixed statements after |
|---|---:|---:|---:|
| Single | 51024 | 3210 | 3210 |
| Pair | 52115 | 3473 | 3210 |
| Quad | 53525 | 3997 | 3210 |

All ten standalone artifacts in each of three policies reproduced
the earlier groupcheck receipt byte for byte on d04323296. Both cursor
revisions passed the compiler and lowering library suites (14 and 95
tests), formatting and Clippy for those two crates. The final compiler
test covers five recognized headers and five exclusions per policy.
No claim is made about preservation of counters outside these captures.
