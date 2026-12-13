# Exact linear identities through successful checked operations

Before measuring, compare to workspace/outputs fbf9cda82. Successful checked
add and subtract arms assert more than intervals. They also establish
integer equalities. Represent each such SSA result as a sparse integer
linear combination of its typed inputs. If a later calculation equals an
already available SSA value of the same type, reuse it and remove that
calculation's now impossible failure. This should simplify split balances,
refunds, netting, repeated sums in different groupings and recombination
of quantities without asking a developer to use unchecked primitives.

Require exact typed equality and a dominating witness, preserving every
earlier panic and effect. Use signed coefficients with checked arithmetic
and a bounded number of terms. No modular wrap reasoning, value hashes
as proofs, speculative calls, or dependence on successful branches that
are not taken. Preserve an overflow that occurs before a cancellation.
Keep the optimization conservative on unresolved types, joins, wrappers
and changed inputs. Compare A/A and repeated interleaved A/B on release
binaries using independent reference arithmetic, ordinary language cases,
Starknet tests and corelib. Check returned witnesses, adverse cases and
target costs, including longer live ranges and code-size regressions.

## Result

The checked success path retains up to 32 sorted terms with signed i64
coefficients and abandons any unrepresentable operation. A later check
disappears only if an exact same-type value is available. Compiler
14110cb39 and the A/A baseline fbf9cda82 each ran the same 45 cases.
Both release ABBA trials matched on Apple M4 Max with one Rayon thread.
17 cases used fewer steps, 33 less estimated gas and eight fewer range
checks. Nothing increased in those measures. Across 16 u128 cancellation
examples, steps went 434 → 386, checks 64 → 48 and gas 63,780 → 61,060.
The longer live range increased holes 145 → 161. The coefficient stress
case also gained one hole. The 59 ordinary examples, 87 Starknet tests
and 738 active library tests had unchanged counters. The two signing
contracts each shed 19 CASM words. The five other artifacts matched.

Run `python3 rounds/relations/review.py` to replay the counter checks
and Lean specification. Rebuild with `rounds/relations/fixtures.py`,
`rounds/language/examples.py --application`, `rounds/flow/core.py`
and `rounds/global/compile.py` with a fresh output and the flags
`--baseline outputs --candidate relations`. Select outputs for both
arms for the fixture control. The compiler's 92 lowering tests passed.
Lean covers the arithmetic implication and the successful witness
update, not the Rust graph traversal or emitted machine code.
