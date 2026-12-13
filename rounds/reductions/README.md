# Fuse a pure nonnegative reduction across a loop

Prior to measurement. Baseline cf0b47df8 with the same stack-loop
budget. Test whether typed accumulator promotion can eliminate repeated
range and overflow checks for contiguous unsigned span sums. Carry the
exact sum in a field element only when a proof rules out wraparound.
The first checked iteration remains intact. On subsequent iterations
all summands must be unsigned, the only failure must be one fixed overflow
payload and the only exit must be exhaustion. Preserve the panic and
successful continuation. Exclude early exits, array appends, multiple
accumulators, unknown AP changes, joins, untrusted conversions and effects.
Check empty, first, intermediate and final overflow, maximal terms, every
supported width pair, aliased uses, multiple accumulators, control-flow
changes, and real application and library suites. Compare actual emitted
gas and AP behavior including code size. Keep default compiler behavior
unchanged. Treat sufficient gas and a justified bound on the number of
terms as explicit proof obligations. Reject the experiment if these are
unavailable. Never infer a memory bound just from the return type of
array_len. Use an independent proof and emitted code checks.

## Rejected delayed-failure pilot

Running the first checked item, checking the remaining pointer distance
fits u64 and converting back only at the end gave the same value/panic.
But an overflow on the second of 32 items now cost 516 steps instead of
132. See rejected.log from the initial ABBA on Apple M4 Max. Reject this
plan. Next restrict eligibility to strictly widening unsigned sums,
also checking the worst-case sum against the output width, before any
deferred arithmetic. Retain a checked cold loop if the upper bound is
inconclusive so that a later overflow cannot be delayed. Check the
upfront overhead and the additional Sierra code against an explicit budget.

## Guarded implementation

The opt-in compiler 72a8101ef executes the first checked iteration
unchanged. For the rest of the input, check that the raw distance of
the remaining one-cell span fits u64, then check the worst possible
sum against the destination type. Only enter the field loop if both
tests pass. Otherwise use the original checked loop. Bounded partial
sums are monotone and the worst possible intermediate is below 2^129.
The exit still has a typed conversion. No unchecked arithmetic may
feed another observer.

On Apple M4 Max, one Rayon thread, budget 256 on both builds, repeated
ABBA against cf0b47df8. The 96-item u32 to u64 span sum with an
initial accumulator of zero computed at the caller fell from 1,764 to
1,405 steps, 192 to 104 range checks, and 189,740 to 147,680 estimated
gas. Its 32-item version fell from 612 to 509 steps. The streaming
variant matched. All 87 application tests retained their counters.
The 71-case Sierra program grew from 45,619 to 45,810 statements.

Costs vary sharply with length and headroom. Among 305 deliberately
boundary-heavy cases, 108 used fewer steps, 154 used more and 43 were
unchanged. The worst increase was 19 steps. Only 108 used less gas,
174 used more and 23 were unchanged. A two-element u32 to u64 sum
rose from 78 to 91 steps. Overflow on element two now costs 122
instead of 103 in the typed fixture, with the same panic and no
further iteration. The full typed program grew from 76,811 to 78,851
Sierra statements. Even when the first element overflows, the
withdrawal may be larger. Sufficient gas and no gas introspection
are required. This is unsuitable as an unconditional default.

See [the independent proofs and bytecode checks](../sumproof).
Build the two source revisions in workspace/tail and
workspace/reductions. Link each through rounds/flow/link.py with
the absolute path to rounds/tail/execute.rs, naming the outputs
workspace/tailrun/driver and workspace/sumrun/driver. Run
`python3 rounds/reductions/check.py OUTPUT MODE` with fresh paths
for control, two typed, two ordinary and one core run. Use
`python3 rounds/reductions/review.py` for counters and pins.

All 738 active core library counters and 349,991 library statements
were unchanged in the interleaved comparison. Three tests are ignored
by the upstream harness.
