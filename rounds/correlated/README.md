# Close a region using repeated SSA operands

Before measurement. The current mixed-direction scheduler bounds each
occurrence independently. Consider a reservation of a units, its reversal
and a settlement of a plus a fee. The old proof permits a larger reversal
than the reservation when they came from the very same immutable input.
That pessimism can force three separate checks.

Try exact lower bounds of linear forms with one coefficient per original
SSA operand. Prove every normalized prefix and suffix nonnegative and
admit only a last check with the same observable fault as every possible
earlier failure. Keep the real order of effects. Use checked host
arithmetic, a bounded search, tested target features and an independently
typed subtotal. Prefer the original scheduling if the new path cannot
strictly improve the number of checks. Include distinct inputs with
identical ranges, partial reversals, negative direction, endpoints,
overshoots, observable intermediate values, distinct errors, long chains
and repeated calls. Verify the mathematical condition in Lean against
signed source semantics. Separately test the concrete Rust algorithm
and inspect emitted code.

Compare to the subtotal normalization compiler in workspace/rebalance.
Run deterministic host oracles, A/A, repeated ABBA, dispatch, mixed
controls and corelib. Measure success and failure, allocation costs where
available, class sizes, actual counters, gas estimates, and regressions.
No protocol changes.

## Results

Compare f5e8d02bf to f23f9cc70 on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. A/A and two ABBA runs over 1,450
cases agreed. 294 had lower gas estimates, 262 used fewer steps,
226 used fewer range checks and 170 had fewer memory holes.
No increases. All fifteen additional suites, including the original
Starknet tests, and the 738 active core tests had unchanged counters.

| Generated workload | Steps | Range checks | Estimated gas |
|---|---|---|---|
| 256 ledger entries | 17,450 → 15,914 | 2,049 → 1,537 | 2,502,730 → 2,262,090 |
| 256 via escrow contract | 29,126 → 27,584 | 3,613 → 3,099 | 3,423,130 → 3,232,950 |

Local dispatch preserved ABI, selectors and syscall counts, including
three storage reads and two writes. The class hash changed. Sierra
fell from 405 to 392 words and CASM from 675 to 631. No conclusion
on compilation speed or proof latency follows from these measurements.

## Assurance and reproduction

Run `python3 rounds/correlated/review.py` from the challenge root
to check the captured outcomes, their source and compiler continuity
and the Lean proofs. 149 release tests passed across compiler and
lowering, plus formatting and scoped Clippy. See
[planner replay](../correlationcheck) and [emitted instruction
replay](../correlatedcasm) for the independent checks. Source-to-SSA
identity and type information remain trusted.

For fresh captures use workspace/rebalance and workspace/correlated
at the revisions above with locked release cairo-compile, cairo-test
and sierra-compile. Give each generator in review.py a fresh output
file and `--baseline rebalance --candidate correlated` twice, with
`--application` on language/examples.py. Use both arms rebalance
for the fixtures.py control. Use flow/core.py for corelib. Give
contract.py a new output path for deployed classes and dispatch.
