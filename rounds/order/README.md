# Transitive order evidence in arithmetic regions

Before measurement. Prove later branches from prior comparisons,
successful integer operations and their existing result bindings.
A comparison can make a checked subtraction redundant if its actual
difference is still available. A chain proving an inequality can
also decide a pure guard without needing a new arithmetic result.
Do not cast an arbitrary field difference based on an analysis fact.
Keep live wrapping results, failure payloads and uncertain branches.
No reasoning from a sibling or an unexecuted branch. Check strict
versus weak orders, reversed operands, shared values, conditional
calls, between-tests, ties, invalid orders and nontrivial joins.

Use the integrated compiler af2058f56 as baseline. Test all integer
widths, independent host arithmetic, early exits, return values,
class sizes and executed counters in repeated ABBA order. Seek
ordinary user-visible impact on bounds and business invariants.
Require explicit work limits and independent proofs. Report cases
where keeping a witness alive increases stack or memory demand.

## Results

Compiler 23162d5c28fc42e5c0f75bf4002d70b90230cbdf on af2058f56.
Apple M4 Max, macOS 15.3.1, rustc 1.97.1, one Rayon worker.
A/A control and two interleaved ABBA executions of the 1,112 integer
cases matched exactly. 656 had lower estimated gas, 258 took fewer
steps and 114 used fewer range checks. 286 used fewer holes and 80
used one more. All other recorded resources were equal or lower.
The remaining twelve repeated suites, including the 87 existing
Starknet tests, were unchanged. Corelib also matched for all 738
executed tests with the usual three skips.

| Case | Steps | Range checks | Estimated gas | Holes |
|---|---|---|---|---|
| 256 requests with invalid rows | 13,228 → 12,098 | 1,405 → 1,179 | 1,452,230 → 1,314,830 | 3,006 → 2,148 |
| Calendar dispatch, 256 valid plus four mixed | 38,222 → 35,650 | 4,431 → 3,917 | 4,390,410 → 4,097,070 | 48 → 32 |

Local library dispatch exercised serialization and storage. All five
entry point tests kept their call counts, ABI and selectors. The
deployed class changed hash. Sierra length fell from 550 to 426 and
CASM bytecode from 884 to 744 words. This is a purpose-built contract
whose reservation helper defensively repeats validation. Network fees
and prover time are outside this boundary.

The pass can discard a known branch only if its selected output is
unused. No fresh difference is synthesized. Lean checks path composition,
branch decisions, ties and unsigned wrap facts for integer semantics.
The binding of these facts to the right SSA edges and their dominance
remains a compiler obligation. All 143 scoped release library tests
passed, including the lowering guard snapshots.

Run `python3 rounds/order/review.py` to check the proof and receipts.
Rebuild the three release tools cairo-test, cairo-compile and
sierra-compile with Cargo locked at each pin in workspace/certified
and workspace/order. Run fixtures.py with a fresh JSON path and
`--baseline certified --candidate order` twice, then with both arms
certified. Repeat the other generators listed in review.py with the
same pair and use `--application` for language/examples.py. Use
flow/core.py with the same options. The class driver in contract.py
links against the respective compiler libraries and requires fresh
workspace/{certified,order}-windows-class paths and a fresh JSON file.
