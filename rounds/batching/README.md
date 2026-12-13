# Amortize implicit metering on bounded groups of iterations

Pre-measurement hypothesis. Even with arithmetic checks removed, the
gas withdrawal and function-call frame around each item dominate ordinary
collection traversals. Clone a bounded number of iterations before the
compiler inserts its gas check, exclusively at direct generated loop tail
sites. Every original step stays in order and depends on the preceding
continuation. Keep explicit metering intact. No path may jump around
the back-edge charge. Reject non-linear recursion, coupons and mismatched
types. Review destructor ordering and short-circuit behavior. Bound growth.
Only enable for callers explicitly accepting changed gas thresholds,
gas introspection and class hashes. Compare 1, 2 and 4 iterations per
group on ordinary code, zero, short, long, break, continue, panic, arrays,
maps, signed, contract and core tests. Check static size, execution resources,
gas and whether the expected call and withdrawal reduction is emitted.
Do not claim equivalence for insufficient gas or programs observing gas.

## Reject arbitrary iterators

The initial unrestricted pilot reduced the 96-byte checksum from
10,093 to 9,088 steps at four iterations but increased holes from 478
to 5,087. The iterator can dispatch into another loop. Restrict the
initial grouping policy to direct span-backed traversals. Match core
definitions by identity. Reject any loop whose state needs a destructor.

The revised test compares the explicit single policy to both pairs and
quads, plus an A/A control. In addition to the 71 examples above, exercise
all four positions in the group, stopping mid-group on every residue,
including panics, explicit gas checks and spans of structs. Use both loop
and inline collection forms. Compare the computed aggregate with a
separate Python calculation. Require the original byte iterator to
remain unchanged, including holes. Check both settings on the 87
application and 738 active library tests, with two passes per setting.

## Evidence and limits

Opt-in revision c4c01eb97. Compare Single, Pair and Quad on the same
compiler, without stack-loop promotion, one Rayon thread on Apple M4
Max. For each alternative, ABBA twice for the examples and Starknet
suite, once for core. The A/A control used all 108 collection examples.
These numbers are specific to this tree. It precedes the ledger changes.

| Workload | Single steps | Pair steps | Quad steps |
|---|---:|---:|---:|
| 2,048 entries with two outputs | 40,982 | 31,772 | 27,164 |
| 96-item prefix array | 4,290 | 3,484 | 3,238 |
| 96-item signed balance | 2,050 | 1,672 | 1,480 |
| 96-item invoice | 2,727 | 2,298 | 2,078 |
| 96-byte checksum | 10,093 | 10,093 | 10,093 |
| 127-item struct basket, both loop forms | 6,305 | 5,799 | 5,543 |
| 108 examples, one run each | 141,400 | 122,253 | 113,225 |
| 87 Starknet tests | 170,180 | 162,348 | 161,161 |
| 738 active library tests | 527,505 | 521,807 | 520,709 |

Quad reduces estimated gas across the collection fixtures from
15,385,580 to 12,334,260 and range checks from 14,849 to 11,593.
Holes rise from 1,968 to 2,120. Of these 108 tests, 61 take fewer
steps, 15 more and 32 are flat. Starknet improves 23 tests with no
step increases. Holes increase 9,609 → 9,728. The library improves
81 tests but slows eight, including two BLAKE2s tests, each by 126
steps. Core Sierra grows from 349,944 to 354,414 statements. Collection
Sierra grows from 51,024 to 53,525. A partial group still requires
the full initial debit, so this mode is not a drop-in replacement for
gas-sensitive programs. Even a single step of a Quad sum needs 4,750
gas in the loop alone versus 1,840 for Single.

The [independent assurance](../groupcheck) identified an additional
eligibility problem. A ByteSpan iterator accompanied by an unrelated
Span argument can trigger the policy. Presence alone does not establish
that the loop advances that span. Keep this result experimental and
evaluate a receiver guard separately.

Run `python3 rounds/batching/review.py` for the retained results.
Link execute.rs against workspace/batching using flow/link.py with
an absolute source path to workspace/batchrun/driver. Run sample.py
with a fresh path, width and suite. Use 1 collections for the control,
2 and 4 applications twice each and 2 and 4 library once each.
