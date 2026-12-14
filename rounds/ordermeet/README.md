# Compose strict and weak proofs from distinct paths

Before measurement. The independent join replay on 72e1ca677
identified two misses on both i128 and u128. The selected minimum is
at most a bound, and a later guard can establish the converse, so
equality follows. The two separate searches were each asking for a
complete branch decision by themselves. Combine partial evidence
from the dominating graph with evidence from all entering edges.
Remove duplicate decision logic. Do not weaken strict comparisons
or use evidence from a single non-dominating path. Exercise every
integer width, weak ties, lack of one direction, comparison ordering,
effects, min and max, typed arithmetic with live results and missing
or consumed search budgets. Measure gas, range checks, steps and
holes. Preserve missed cases and any adverse change.

Compare a third standalone patch to workspace/orderjoins.
Require a host oracle, A/A, repeated ABBA, unchanged earlier
application controls and corelib. Check standalone applicability,
Lean and focused comparison cases in the compiler. Reuse the
joined decision proof if the exact rule is unchanged.

## Outcome

Standalone 72e1ca677 to 172685f8e, Apple M4 Max running macOS
15.3.1 and Rust 1.97.1. A/A and two matching ABBA trials in release
mode with one Rayon thread. Of 1,927 targeted tests, 966 take fewer
steps and less gas, 960 have fewer memory holes and no recorded
resource rises. The 256-fee example takes 9,097 → 8,563 steps and
976,630 → 923,230 gas. All 14 earlier suites and the 737 active core
tests retain identical resource counters. The standalone compiler
passes all 79 lowering unit tests.

Locally dispatched pricing with storage at 256 rows takes 36,835 →
36,448 steps, 4,398,310 → 4,358,330 estimated gas and 1,805 → 1,677
holes. All 3,998 checks, three library calls, three reads and two
writes remain. The class has 717 CASM words compared with 845 and
408 serialized Sierra words compared with 532. Same ABI and selectors,
different compiled class hash. The additional detailed VM and path
checks are in ../ordermeetcheck.

Run `python3 rounds/ordermeet/review.py` to check the archived traces,
shared control revision, fixture digests, class and Lean obligations.
The proof combines valid facts at the point of the decision. Correctly
finding the facts and matching the semantics of the lowered branch
remain implementation obligations.

Apply ../uporder/guards.patch, ../orderjoins/joins.patch and meet.patch
in order via git am to 5972a12ed. The resulting tree was checked
against the standalone candidate. For new measurements build locked
release cairo-test and both compiler CLIs in workspace/orderjoins
and workspace/ordermeet. Run fixtures.py with a fresh output path
and --baseline orderjoins --candidate ordermeet twice. Use orderjoins
on both sides for A/A. The earlier sources in review.py accept the
same arguments, adding --application for the 146-case language suite.
Use ../uporder/corelib.py for the standalone core and contract.py
with a new path for the dispatch control and two trials.
