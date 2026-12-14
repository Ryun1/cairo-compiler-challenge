# Bound an entire chain of private loop updates

Before measurement. Compare to the combined 482fea4d1 release.
The existing zero-origin proof recognizes one update per loop-carried
total, with an independent checked counter and a single observer at
exit. Generalize this to ordered sequences such as gross, tax, credit
and adjustment updates of one total per iteration. Charge every term
for every permitted visit even if its update occurs before the counter
test, or an earlier unrelated failure interrupts the visit. Do not rely
on cancellation. The sum of all negative bounds and the sum of all
positive bounds enclose every prefix independently.

Require actual typed widening, exact checked operators, first-arm
success, no intermediate observation, no alternate update binding and
independent zero-origin and checked counter proofs. Never assume a
length bound from span typing. Reject a used intermediate, alternate
join, unknown sign, multiple back edges, host overflow or an unsafe
prefix, even if the final amount is small. Keep all other instructions
and effects in place, including array reads and earlier panics. Use
the existing allowed typed exit conversion at the original boundary.

Compare signed adjustments, unsigned multi-line subtotals, multiple
totals, zero and maximum lengths within the test domain, interleaved
unrelated effects and failed reads. Include excess-width and negative
controls, live prefixes and ordinary applications. Run original
test vectors, counter and compiler checks and Lean for the recurrence
argument. Inspect actual emitted code and preserve every adverse result.
This does not authorize use of a span length as a mathematical u32 bound.

## Results

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread,
482fea4d1 to eeba8580c, release builds with identical Cargo.lock.
The focused same-code control matched. The following are deterministic
VM counters from two identical ABBA trials, with setup included.

| Case | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Net and volume, one record | 66 → 75 | 2 → 6 | 6,640 → 7,820 |
| Net and volume, 256 records | 11,172 → 6,591 | 1,787 → 261 | 1,242,190 → 677,270 |
| Two settlements, first one row then 256, dispatched | 32,497 → 29,953 | 4,121 → 3,358 | 3,795,790 → 3,487,980 |
| Two settlements, one row each, dispatched | 622 → 628 | 41 → 43 | 322,690 → 323,430 |

For the 133 focused cases, 50 improve all three measures, four
single-row cases regress, and 79 are unchanged. No memory-hole change.
The 1,015 cases across eight earlier suites and 738 core tests have
identical counters. Five contract tests also passed a release-specific
same-code run and two ABBA trials. The other two short dispatch cases
regress three steps, one check and 370 gas each. The 64-row dispatch
saves 624 steps. Both multi-call cases keep three LibraryCall, three
StorageRead and two StorageWrite operations. This is local library
dispatch. The ABI and selectors match. The emitted class changes from
899 to 808 CASM words and from 536 to 506 serialized Sierra words, with a
different compiled class hash.

## Replay and scope

Run `python3 rounds/charges/review.py` at the challenge root. This
checks the Lean arithmetic argument, exact fixture regeneration,
the earlier compiler at the common boundary, repeated trial counters,
class comparisons and the declared revisions. The two added compiler
fixtures show one final projection for two signed i16 edits and both
original checks for i32 edits that might exceed i64 in combination.
All 38 compiler and 125 lowering unit tests passed, as did formatting
and scoped clippy. Applying updates.patch via git am to 482fea4d1
produced tree 64a52b3f17bddf831d1ece53f43e1600791df7f6.

For fresh captures use release cairo-test, cairo-compile and
sierra-compile from the two clean trees in workspace/meridian and
workspace/charges. Run `python3 rounds/charges/fixtures.py NEW.json
--baseline meridian --candidate charges` twice, then with meridian on
both sides for the control. The same invocation on each source in
review.py regenerates the older suites with --application for the
language workload. Use rounds/flow/core.py for corelib. In a fresh
workspace with the release dependency libraries, use
`python3 rounds/charges/contract.py NEW-DISPATCH.json` for class
linkage and interleaved dispatch.

Charges.lean checks a sequence of visits, each potentially incomplete,
with separate positive and negative margins. Monotone.lean connects
the maximum accepted count to all shorter traces. These theorems assume
the typed term bounds, count and observation conditions recognized by
the lowering pass. They do not establish Rust extraction correctness,
arbitrary VM traces, gas exhaustion or elapsed proving time.
