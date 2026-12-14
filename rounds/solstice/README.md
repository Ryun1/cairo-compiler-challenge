# Compose bounded arithmetic and control-flow optimisations

Before measurement. Starting from the meridian integration, include
ordered reductions, comparison translation, known constructors,
equivalent branches, exact frame lengths, bounded wide expressions
and scaled quotients. Use existing Sierra primitives and default
resource accounting. Do not enable the alternative refund or explicit
identity policies. Compare equivalent programs with meridian and connect
identical cases to the earlier releases. Include narrow and wide
arithmetic, short loops, decoding, classes, storage, actual contract
dispatch and independent corelib and compiler checks. Check that
failure order, ABI, calldata and syscall counts remain compatible.
Report resource regressions and record interactions between passes.
A local reduction in VM steps need not imply lower gas, compile
latency or proving time. Require fresh negative tests before admitting
additional recognisers.

## Integration results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread for the
release comparisons. Starting from eeba8580c after meridian, apply
4c02e13a8, c7ec31b1e, 2f09588f8, 983dbfadb, e6208b78a and
562c46a3c. Combined pin 929846111cfb9d0155c84fe78bb58f143d1dc73a.
The 32 common suites match meridian exactly on the input side.
On their 17,017 cases 970 use less gas, 800 fewer steps and 716 fewer
checks. There are 55 increases in holes and no other increases. The
3,618 cases in six extension suites include 893 step, 1,660 gas and
751 check reductions. Four short accounting cases increase all three
measures, by at most nine steps, four checks and 1,180 gas. Holes
increase in 231 cases. The 738 enabled core tests have four improvements
and no regressions. Focused cases overlap in purpose. They do not
represent a production workload distribution.

The 87 unchanged contract tests and 59 general language examples
match meridian. Relative to the earlier f8bc09b8f control the
contract tests retain 178,357 → 168,211 steps and 66,304,084 →
64,989,194 gas. The examples retain 82,832 → 59,116 steps with
two regressions. A transfer still takes 308 incremental steps
versus 350, and 243,620 estimated gas versus 256,360. The same
seven class sizes and signature workloads match meridian.
The staking project compiles to 84,116 statements versus 84,282
on meridian and 84,889 on the earlier control.

The independently measured strict packet workloads improve 54
step and gas counts, 53 range-check counts and 35 hole counts,
with no increases. The exact batch through the gateway takes
84,949 → 81,621 steps, 7,186 → 6,418 range checks and 9,058,770
→ 8,672,210 gas. It retains one LibraryCall and 769 holes.
The spanproof cases retain identical counters. Both packet suites
include A/A and two matching ABBA trials.

## Developer experience and checks

The editor reproduces 144 fresh states across arms. All 120 edited
states match fresh diagnostics including 78 invalid inputs. Against
meridian, median warm latency was 95.3 → 99.7 ms, five wins in
12 comparisons. The same-code medians were 132.1 and 166.1 ms.
Scarb against f8bc09b8f used eight ABBA cycles, matching repeated
outputs within each release. Single-thread fresh 1,008 → 1,033 ms,
edit 276 → 281 ms. Four-thread fresh 611 → 648 ms, edit 295 → 305 ms.
Timings on this busy shared host are adverse and noisy. No speedup
claim for compilation or proving.

Format and scoped lint passed, as did 112 examples and integration
tests. The sole failure among 619 library tests was the stale token
bridge snapshot. The separate test-only change 32495addc and both
affected suites are documented in bridgefix. This comparison retains
the original pin and failure.

Follow the five-script meridian replay instructions with directory
solstice. Fresh comparisons use meridian and solstice for paired
suites, retaining the same earlier compiler for cumulative classes,
signature, transfer and staking controls. The suite names and sizes
are in review.py, with common entries inherited from meridian.
