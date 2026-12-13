# Schedule checks over mixed credits and debits

Before measurement. Replace the requirement for identical arithmetic
operators throughout a chain with a certificate about the original
prefixes. For example a credit of 256, a debit of an unsigned byte and
a credit of 256 cannot fail on the debit. The first and last credit
have the same failure behavior and the final mathematical balance is
the largest. A single checked credit of the exact subtotal suffices.

Use b1225347895b106c6d332ff5c2106d363cddc665 as the isolated control.
Seek a bounded search for cheap schedules across ordinary signed and
unsigned accounting, quota enforcement and bounded corrections. Treat
all original intermediate results as observable unless closure follows
from SSA use counts. Distinguish an impossible exceptional edge from
a shared exceptional continuation. Preserve evaluated inputs, effects,
all possible exits, source order of observable work, target capabilities
and the original type at every retained boundary. A final balance alone
is insufficient if an input can make an earlier prefix fail. In particular
compare first failing instruction and payload with the source oracle.
Refuse missing bounds, excessive compile work or a missing legal plan.

Exercise exact thresholds, mixed directions, different error messages,
repeated corrections, live intermediates, branches and unrelated effects.
Include source-level and deployed accounting workloads and existing
application controls, stable A/A, two interleaved ABBA captures, target
fallback, proof of the envelope and handler conditions, comparison of
emitted code and explicit costs on early rejection. Keep adverse results.

## Outcome

The candidate e1f000cd8b1596549363ee538b703059bd1eb65e on b12253478
partitions at most 32 checked additions and subtractions. For each
segment, track the sum of lower bounds in the direction of the first
movement. Reject a negative prefix or a final sum below a prior peak.
The latter condition proves every suffix is nonnegative. Every prefix
then lies between the opening balance and the final value. A movement
in the other direction cannot be the first failure. Retain the last
check only if the potentially failing operations have the same handler
and bindings. Search minimizes the number of checks within these rules.
It does not minimize total VM cost.

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread, A/A
followed by two ABBA runs of 1,551 cases found 774 lower gas estimates,
669 fewer range-check counts, 659 shorter paths and 440 cases with fewer
holes. **91 early panics cost up to 11 more steps.** Each retained the
expected panic value. The later subtotal experiment in
[rebalance](../rebalance) tackles that cost. All 13 additional ABBA
suites matched, as did the 738 executed core tests with three skipped.

| Workload | Steps | Range checks | Estimated gas |
|---|---|---|---|
| 256 billing records | 11,819 → 7,979 | 2,049 → 513 | 1,325,230 → 833,710 |
| 256 records via the billing contract | 32,724 → 28,869 | 4,641 → 3,099 | 3,854,890 → 3,361,450 |

The local contract run includes serialization, calls and storage.
The ABI, selectors and syscall counts matched and the class hash
changed. CASM fell from 744 to 640 words. Sierra grew from 420 to 440.
The billing program is a generated benchmark. No real proving timing
or network fee inference follows.

## Reproduction

Run `python3 rounds/crest/review.py`. This checks the stored resource
vectors, ABI and Lean argument. See [schedulecheck](../schedulecheck)
for replay of the Rust scheduler and [crestcheck](../crestcheck) for
emitted-code checks. All 146 scoped release tests passed, including a
partition oracle over 46,656 short programs. The source-to-SSA mapping
and the compiler as a whole remain outside the formal argument.

For fresh runs, use locked release builds of cairo-test, cairo-compile
and sierra-compile in workspace/envelope and workspace/crest. Supply
fixtures.py with a new output file and `--baseline envelope --candidate
crest` twice, plus both arms envelope for A/A. The other generators
are listed in review.py, with `--application` on language/examples.py.
Use flow/core.py for the core suite. contract.py takes a new output
file, reuses the envelope-payroll-class driver and links a new
crest-billing-class from the release libraries.
