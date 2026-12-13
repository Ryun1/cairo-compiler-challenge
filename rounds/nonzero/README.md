# Reuse after proving a runtime divisor is nonzero

Baseline 359688554 on the combined compiler. Ordinary `(x / d, x % d)`
still invokes two safe divisions even after the zero guard is merged.
CSE ran before the two values of type NonZero were identified. Revisit
available computations only if guard elimination actually exposed a
payload equality. Expect one division on the common successful path,
including u128. This should also apply to equivalent casts. Check
zero-divisor panics and their exact payloads, changed operands, early
returns, non-dominating branches, effect order, wide linear guarantees,
compile overhead and the emitted CASM. Require prior dominance, checked
core operation identities and total deterministic reuse. Compare paired
release counters, a same-build control, ordinary cases and actual core
and contract tests. Watch for longer live ranges or changed inlining.

## Result

On Apple M4 Max with one Rayon thread, the same-build control and
two paired ABBA trials matched. The 96-price split took 4,257 → 3,307
steps, 1,051 → 671 checks and 518,270 → 387,170 estimated gas. 18 of
29 cases improved on both gas and steps. Batching 32 calls returning
pairs increased memory holes by 96 for u8 through u64 and by 32 for
u128. No other counters rose. The unresolved full-width u256 cases
retained both checks. 59 language examples, 87 Starknet tests, 738
active library tests and seven compiled classes were unchanged.

Run `python3 rounds/nonzero/review.py` for Lean and counter validation.
Repeat the commands in [relations](../relations/README.md) with
`--baseline cohort --candidate nonzero` and this directory's
`fixtures.py`. Both arms use cohort for the A/A control. The proof
uses immutable SSA operands, identical guards and total nonzero division.
The intermediate effect may exit or panic. The implementation applies
the existing dominance walk selectively. 95 lowering tests passed.
The proof does not certify Rust dataflow, liveness or CASM.
