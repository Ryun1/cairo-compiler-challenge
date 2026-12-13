# Directly compare two pairs before batching

Pre-qualification plan. The single-pair entry materially reduced steps
for long inputs, but forcing a short remainder through two withdrawals
still cost resources in short Starknet and wrapper tests. Among the
pilots, compare two pairs directly before requesting eight. In particular
this lets an empty span, a singleton or a mismatch in either of the
first two lanes exit without entering a recursive function.

Require the same explicit cfg and rollback policy, compare against the
same c06331688 release and fixtures as the first experiment, include
A B B A and default/identity controls, retain adverse padding and
size effects. Extend both the formal short-circuit proof and artifact
replay to the new entry. Do not count test assertion improvements
as faster storage, fee reductions, or a proving result.

## Measured follow-up

Revision `76806da4681daffdd683a4eb22f39b6b0b178c0b` adds one direct
pair to the preceding opt-in implementation. The [main report](..)
includes common methods, commands, controls and limits.

| Equal input | Steps | Estimated gas | Range checks |
|---|---:|---:|---:|
| 96 u64 items | 2,359 → 1,237 | 242,610 → 126,560 | 97 → 42 |
| 257 u64 items | 6,223 → 3,081 | 640,280 → 315,230 | 258 → 103 |
| 1,024-felt ABI spans | 23,687 → 10,856 | 2,441,120 → 1,113,570 | 1,036 → 401 |
| 257-u64 ABI arrays | 17,096 → 13,961 | 1,835,710 → 1,511,360 | 1,803 → 1,648 |

A mismatch in the first of 1,024 ABI felts takes 4,236 → 4,220 steps,
and the last 23,673 → 10,844. Typed tests improve in 174 of 243 cases,
ABI tests in 78 of 99 and Starknet tests in 23 of 87. In these three
suites no step, gas or range-check count rose. However, 23 early ABI
exits used 10 memory holes instead of one. The class grew from 849 to
1,309 CASM words. This mode remains an explicit tradeoff for callers.

All 738 active core tests pass. Sixty-six improve in steps and gas
and 17 regress, at most 31 steps. Range checks fall in 58 and holes
in 39, with no increases. The 87 Starknet tests total 168,447 →
161,186 steps. The storage byte-array test includes output comparisons,
so this reduction does not establish a cheaper storage operation.
The separate 59 language tests include two eight-entry assertions that
each cost one extra step. Prefix and filter tests use array equality
in their assertions. Their deltas do not demonstrate faster prefix
or filter production code.

`pilots.json` retains the seven follow-up probes as counter changes
relative to the same three baseline suites. Gate and gate4 test length
before grouping. Gated directly compares one pair first. Empty checks
for exhaustion after one pair instead. Two directly compares a second
pair. Two_gate and empty_gate add a length check. The selected two
pilot's VM counters match all three repeated suites. The review
reconstructs every delta, digest and selected counter. Relative to
the single-pair candidate, the second direct comparison eliminates
the earlier ABI and Starknet step regressions and costs more for
some lengths and more deployed code.
