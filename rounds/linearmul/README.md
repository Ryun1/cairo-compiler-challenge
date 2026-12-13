# Preserve equations through integer representation selection

Before measurement. The earlier signed-only extension (3bbc7bd24)
removed 256 range checks on ledger_256. It missed the half-width i128
case, where the compiler had already replaced the subtraction and
products by bounded operations, disconnecting their integer facts.
Treat a bounded product as an opaque atom keyed by both SSA operands
up to commutation. Treat bounded add/sub on exact typed rectangles
as a linear relation and an integer widening as the same value.
Require a dominating witness of the original exact signed return type.
Exclude field casts, noncanonical bounds, altered products and
unprovable operations. Cap analysis and reject missing facts.

Compare the two remaining checks in the i128 expression, looking to
remove the penultimate check and preserve the independent final sum,
including its exact positive overflow. Exercise swapped products,
misleading same-type values, extreme operands, effects, unsigned
controls, different previously computed groupings and joins. Track
deployed size, negative changes, active core and application behavior.

## Release result

Compiler 27cd1388f versus 3bbc7bd24 on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. Two ABBA cycles on 535 checked examples
gave identical counters. 294 used less gas, 290 fewer steps and
290 fewer range checks. No recorded counter worsened in these suites.
The batch that keeps every intermediate net value for 256 rows went
from 16,971 → 15,691 steps, 1,280 → 1,024 range checks and
1,786,600 → 1,640,680 gas. Four older linear cases and 21 parameter
cases also used less gas. The other suites, including 146 ordinary
and Starknet tests and 738 active core tests, stayed flat.

All 12 compiled classes preserved ABI and selectors in one ABBA
cycle. The i128 cancellation class fell from 323 → 305 Sierra words
and 399 → 357 CASM words. Its checked-prefix variant grew from
305 → 317 Sierra words while shrinking 467 → 397 CASM words.
Changing the product or its branch kept the entire class receipt
unchanged. The Lean substitution lemma assumes the atom keys
correspond to the same actual operands, typed witnesses are live
and prior operations completed. It does not verify compiler SSA
or prove the entire backend. See ../linearmulcheck for separate
translation tests.

Run `python3 rounds/linearmul/review.py` with Lean on PATH. The
review regenerates inputs, checks the common pins, replays the
arithmetic model and checks ABBA counters, control and class receipts.
For a fresh run use the locked release cairo-test in workspace/relation
and workspace/linearmul. Run fixtures.py, relation/fixtures.py and
the controls listed in relation/review.py twice with fresh output
paths followed by `--baseline relation --candidate linearmul`.
Add `--application` for language. Run the main fixture once with
relation on both sides, flow/core.py once for the pair and deployed.py
with a fresh output file while the release dependencies are present.
Format, scoped Clippy and 135 compiler and lowering tests passed.
