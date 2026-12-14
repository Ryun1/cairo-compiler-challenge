# Isolate order propagation for upstream review

Before measurement. The integrated compiler has over 120 local
changes beyond the challenge pin. Test whether the transition from
two comparisons to a third guaranteed decision can stand alone on
5972a12ede7ef3e197da187f10c5ff20ca47278b. Use only integer externs,
SSA use counts, predecessor counts, dominance and the validation
entry point already provided in that revision. Bound the size of a
graph admitted to the original set-based dominance implementation.
Leave disabled optimization modes and the external signature intact.
Require a single reapplicable patch with regression tests and no
dependency on experimental backend capabilities or compiler drivers.

Repeat all source and execution cases in order against workspace/base,
including the calendar class, plus the ordinary 87 Starknet tests,
corelib and release package tests. Check upstream application cost,
class hashes, compatibility, CASM operations and missed opportunities
relative to the integrated optimizer. Check acceptance, failure and
tie behavior. Preserve size, memory and startup regressions. Use exact
artifact checks and retain results locally for later review. No change
to challenge inputs, scoring, compiler corelib or VM.

## Independent application and cost

The six-file [patch](guards.patch) creates compiler
16cd0d6e568ca5f4fca6442813e1cf7173016d7b. Applied with git am in a
fresh detached checkout of 5972a12ed it produced the identical Git
tree. All 79 release library tests for cairo-lang-compiler and
cairo-lang-lowering passed, including the guard snapshots. The
disabled branch of the optimization strategy is unchanged.
A 256-block limit caps the upstream dominator-set allocation.
Each query examines at most 64 edges, each function at most 4,096.

The [booking contract](../order/windows/lib.cairo) is unchanged from
the integrated experiment. Dispatch with the 256-request batch
plus invalid rows and a state read took 44,418 → 41,075 steps,
5,201 → 4,430 range checks, 1,354 → 1,332 holes and
5,238,170 → 4,849,680 estimated gas. All five tests had fewer
steps. Three library calls, three reads and two writes in the large
case matched. Class Sierra length fell from 564 to 454 and CASM
from 932 to 769 words. The class hash changed. ABI and selectors
matched. These local execution results do not measure proof time.

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon worker,
compile.py measured fresh compile processes under load with an
A/A warmup then six alternating ABBA and BAAB cycles. The five small
functions in branches.cairo lost two of five comparison calls and
their CASM text shrank from 192 to 150 lines. The 128 independent
functions lost 128 of 384 comparisons. Median compiler CPU on this
case increased from 626.4 to 643.5 ms and median peak RSS fell
from 294.6 to 290.8 MB. Both 32-link and 160-link chains retained
the final comparison. The latter produced identical output. See
compile.json for each process observation. These results do not
establish a compilation speedup.

See [ordercheck](../ordercheck) for independently reconstructed
branch behavior. Both patch variants generated identical CASM and
hints in those ten modules. The proof covers the selected paths and
the mathematics of the decision rule, with the compiler and the
operand mapping outside the kernel.

## Test outcomes and reproduction

A/A and two ABBA captures agreed. In 1,112 focused tests 656
had lower gas estimates, 319 fewer steps and 219 fewer range
checks. 286 had fewer memory holes and 80 had one more. The 12
additional ABBA suites including the 87 original Starknet tests
were unchanged. All 737 active upstream corelib tests matched.
The initial harness rejected the upstream count because the
integrated compiler added test_word_join_and_constant_division.
corelib.py requires the upstream count on both sides and the same
three skipped print tests. No upstream source or scoring changed.

Run `python3 rounds/uporder/review.py` from the challenge root to
check the proof and receipts. For fresh measurements apply
`git am /path/to/guards.patch` at 5972a12ed. Keep the unmodified
and patched trees at workspace/base and workspace/uporder. Use
`cargo build --locked --release -p cairo-test -p cairo-compile -p sierra-compile`.
Run the generators listed in review.py twice each, each with a
new JSON path and `--baseline base --candidate uporder`. Use
`--application` for language/examples.py, and both arms base for
the order control. Use corelib.py for the paired upstream suite.
contract.py takes a new JSON path, compile.py --run requires an
unused compile.json path. Binary digests may differ on a rebuild.
