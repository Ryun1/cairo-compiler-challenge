# Full-width balances with a shared terminal check

Before implementation. Use the 077c9d25b combined release as
control and branch from its test-only correction 9e3ad2090.
Extend the existing u128 region planner. Keep the typed subtotal
when it covers the full region. For a left spine of checked
subtractions with nonnegative costs the successful result is the
opening balance minus all costs. If a prefix would fail the final
mathematical balance is negative. The existing multiplicity cap
makes its canonical field representative at least P − 2^250,
well above the u128 split boundary. Use a single split with no new
hints or VM features. Preserve the original identical panic
continuation, closed uses and total-operation barriers. Do not apply
this argument to right-associated subtraction or a mixed sign DAG.

Also try computing multiplicities from consumers to producers in
a closed pure addition DAG or a debit spine. A repeated immutable
amount is eligible for multiplication by its natural coefficient
using a target-supported immediate. Preserve multiplicity of every
input occurrence, including shared internal nodes. Reject an invalid
topology or equation, unpriced materializations or missing operations.
Check the schedule against the input graph and retain the original
plan if the saving is insufficient. Include both an operation and
a failure cost bound. A previous immediate failure can still be
more expensive, and preserving gas budgets or trace lengths is
outside this semantic contract.

Check this argument in Lean. Inspect emitted instructions, verify
control-flow exits and test typed runtime inputs covering full-width
values, boundary coefficients, aliasing, early errors, caller-visible
partial results and unchanged opposite-sign or effectful controls.
Compare same-release A/A and repeated ABBA with host-generated
expectations, prior arithmetic and language suites, and corelib.
Report all regressions in steps, holes, range checks and estimated
gas. Treat dynamic record workloads and literal tests separately.

## Result at 97b23ccf0

The first patch implements unrestricted u128 subtraction on closed
left spines. It uses the cost guard for full-width sums because
the installed overflowing_add and overflowing_sub charge the same
three steps on success and five on failure. At the default target
the minimum uncompressed length is nine. Reuse a closed typed debit
prefix when available. The next [balanceform](../balanceform/README.md)
patch adds the independent weighted schedule.

Measured on Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon
thread. Control 077c9d25b and candidate 97b23ccf0 (following the
test-only 9e3ad2090). An equal-arm control and both ABBA trials
were stable. Of 405 Cairo checks, 96 use fewer steps and 30 use up
to 35 more. Gas estimates fall on 126 without increases. Range
checks fall on 102 and increase on 24 by up to two. Holes rise on
78 by three and fall on 30. All counters in the five earlier
suites (1,953 cases) and 738 corelib tests are unchanged.
Formatting, scoped Clippy and 177 release library tests passed.

A separate public caller ran 2,685 inputs in ABBA order on a common
interpreter. There were 1,279 exact panic packets. The assembled
module goes from 8,868 to 5,046 words. These simple entry points
have no gas parameter. The gas estimates above apply to the Cairo
tests including their harness.

| Public call for 32 fees | Steps | Range checks | Holes |
|---|---:|---:|---:|
| Sufficient balance | 102 → 40 | 32 → 1 | 11 → 14 |
| Last charge fails | 114 → 57 | 32 → 3 | 1 → 1 |
| First charge fails | 21 → 56 | 1 → 3 | 94 → 1 |

370 of 1,406 successful calls improve in steps and checks with three
additional holes each. No successes use more steps. Failures are
mixed, 191 take fewer steps, 279 take more. A shared error exit
enables delaying the check, which forfeits the early return.

Run `python3 rounds/balanceplan/review.py` and
`python3 rounds/balanceplan/runtime.py`. The first checks the
source, counters, controls, and Lean arguments for prefix equivalence,
field residue, canonical split and arbitrary witness constraints.
These theorems assume the certified interval and closure conditions.
The second checks the separate caller and all typed outputs. Use
live for fresh execution and capture in an empty evidence directory
for a new compilation. For suite capture run each generator named in
review.py with a fresh output path and --baseline zenith --candidate
balanceplan, adding --application on language/examples.py. Repeat
with flow/core.py. Use zenith on both arms of the focused control.
