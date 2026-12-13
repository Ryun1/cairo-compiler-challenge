# Structural sharing in constant folding

Before pilot, using the release compiler 9c2251d537405dc5cce7ae70f41121122879090a
and its unchanged corelib. Hypothesis: retaining the entire vector of known
array elements for each append and pop grows quadratically with source array
length. Persistent array facts could reduce peak compiler memory and compilation
time on large calldata and generated tables. Keep all prior snapshots,
divergent control flow, order, unknown values, panic data and specialization
identical. Keep work and allocations small for ordinary short lists.

Compare isolated release CLI runs measuring peak RSS, CPU time and elapsed time
on the same host with warmup, A/A control and paired A/B/B/A repetitions. Check
byte-identical outputs from raw Sierra and linked CASM. Include short and mixed
cases and unchanged applications. Retain weak, neutral and adverse findings.
No claims about faster execution of the user's contract.

## Second hypothesis after profiling

The 4,096-element baseline pilot reached 2,438,529,024 bytes of peak RSS.
Sampling the compiler showed a costly second operation inside
`inner_apply_inlining`. Splitting the statement vector at each call keeps
the original allocation for the visited prefix and allocates a fresh copy
of the entire tail. Repeated calls in one block can retain a quadratic number
of statement slots even without array operations. Test a separate inliner
commit after the array-fact commit. Keep the unvisited suffix in a cursor
and consume it once. Verify every return path, diagnostic and skipped block,
with branch, panic, repeated and nested-call controls. The stage comparisons
must distinguish savings from array facts and inlining.

## Comparison plan

Arm A is 9c2251d53. Arm B adds the array arena at 53676af86.
Arm D applies only the inliner change to A at 68d5fa23c. Arm C combines
both changes at dac5d1457. All use unchanged examples, Starknet application
project, corelib, Cargo.lock and the same four release tools. The B and D
worktrees preserve copies of the corresponding release binaries. For each
input, warm up each compiler and verify identical outputs. Run four additional
A controls, followed by ABDCCDBA twice. This gives four measured invocations
per arm with each pair interleaved in both orders. Do not count warmups or
control invocations toward paired medians.

The timed process includes compiler startup, parsing, type checking, lowering,
optimization and writing Sierra. The ERC20 case runs starknet-compile on the
original Cairo project and serializes the complete class. Verify CASM separately
for ordinary compiler inputs. Capture Darwin wait4 maximum resident bytes and
user plus system CPU seconds for each child. Include elapsed seconds and
one-minute system load because the development machine is shared. Each run
uses one Rayon thread. Preserve all raw measurements and negative outcomes.

The table and portfolio cases are explicit generated source data. Ladder is
a generated chain of runtime arithmetic operations with forced inline calls
and no arrays. Treat these as stress cases. Ordinary inputs are the compiler's
examples project, unmodified upstream ERC20, and the record codec used in
the previous round with its tests removed. The guard fixture includes nested
inline calls, panic data, conflicting branches and overlapping subviews.

The initial, arena, tails and combined JSONL files preserve exploratory observations.
The latter three were built in the same persistent path successively. Their
mode field records this location. Pilot source uses the same table generator
and a common file named source.cairo. No pilot timings enter the comparison.

## Measured compiler results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1. Values below
are paired medians. The two middle columns isolate the two changes.
Every raw Sierra and independently compiled CASM text matched byte-for-byte
on all eight ordinary CLI cases. The complete ERC20 class JSON matched
byte-for-byte across all four arms, including all 11 external entry points.

| Case | A MiB | B MiB | D MiB | C MiB | CPU seconds A → C | Elapsed seconds A → C |
|---|---:|---:|---:|---:|---:|---:|
| Table of 32 felts | 260.2 | 260.0 | 259.9 | 259.3 | 0.589 → 0.623 | 0.615 → 0.643 |
| Table of 1,024 felts | 436.8 | 430.1 | 311.9 | 304.7 | 0.764 → 0.704 | 0.939 → 0.875 |
| Table of 4,096 felts | 2325.1 | 2331.5 | 524.8 | 450.0 | 2.608 → 2.201 | 3.736 → 3.223 |
| 512 transfer records | 371.2 | 373.7 | 309.4 | 309.5 | 0.767 → 0.772 | 1.072 → 1.195 |
| 2,048 arithmetic calls | 512.1 | 517.0 | 350.4 | 357.8 | 1.396 → 1.341 | 1.718 → 1.536 |
| Guards | 262.4 | 262.8 | 262.3 | 262.3 | 0.621 → 0.623 | 0.899 → 0.918 |
| Record codec | 275.4 | 275.4 | 275.4 | 275.4 | 0.665 → 0.677 | 0.762 → 0.740 |
| Upstream examples | 271.3 | 270.9 | 271.1 | 271.2 | 0.674 → 0.659 | 0.847 → 0.802 |
| Upstream ERC20 | 397.4 | 397.4 | 398.1 | 397.9 | 0.965 → 0.910 | 1.228 → 1.400 |

The clearest gain is peak compiler memory for long straight-line generated
code. The 4,096-word case used 80.6% less, a factor of 5.17. Its four
control measurements ranged from 2321.4 to 2325.0 MiB. The inliner alone
removes most of the peak. Once that is removed, sharing array facts
saves another 74.8 MiB on this input. The arena alone slightly increased
RSS here. The array-free chain used 30.1% less peak memory with both
changes. Small or conventional projects showed essentially flat RSS.

**Timing caveat.** One-minute load ranged from 20.7 to 29.8 on 14 cores.
The 4,096-word case used 15.6% less median CPU, while the 32-word case
used 5.8% more. The portfolio and ERC20 elapsed medians rose by 11.5%
and 14.0% respectively, despite CPU changes of +0.7% and −5.7%. Retain
these negative observations. Establishing latency effects requires a quieter
machine and more repetitions. There is no claim of universal speedup,
Scarb performance, reduced VM work, proving throughput or fees.

## Design and assurance

* Each array fact names an immutable half-open window into a compiler-owned
  buffer. An append at the physical end grows that buffer. An append to a
  stale prefix copies exactly the visible elements. Both pops adjust a bound.
  On a straight-line chain this stores one element per append. A large number
  of independent stale-prefix forks can still consume quadratic space.
* Each inlining frame may suspend a tail for its last block. When the tail
  is longer than the prefix, move the shorter prefix and consume the original
  tail once through an owning iterator. If the prefix is longer, split off
  the direct tail. A skipped return block still receives the unvisited
  statements. The order of nested bodies and their returns stays unchanged.
* Windows.lean proves nine results on the abstract store, including preservation
  of *every* valid older window and exact front/back results. Tail.lean proves
  four results including equivalence of the eager and deferred linear schedules
  for arbitrary deterministic callbacks, nested insertions, stops and errors.
  The Lean proofs omit the Rust implementation, its allocator and compiler IR.
* The Rust tests cover 8,190 split schedules, nested and repeated inlining,
  a folded panic and an impossible enum whose inlined function cannot return.
  The IR fixtures were generated on the old inliner before changing it.
  A separate Rust harness compiles the actual helpers and their differential
  tests. Fourteen intentionally faulty variants were rejected. One alternate
  threshold survived. With a single pending element the current call is the
  last materialized statement, so draining that call also leaves the pending
  element intact. This is expected under the scan invariant.
* All arms produced the same recursive-inlining diagnostic, same four guard
  outcomes and resource counters, and identical guard Sierra/CASM under the
  avoid-inlining strategy. The separate wallet release gate checked the
  previous 109 focused results in A/C/C/A order. Every VM counter, class ABI,
  entry point, size and compiled hash matched the prior baseline. The wallet
  class driver was linked against each release's own libraries.
* A separate A/C/C/A run passed all 738 active corelib tests with three
  already ignored print cases. The same order passed 87 upstream Starknet
  applications and 59 language tests. Every tracked counter was unchanged.
* The array-only, inliner-only and combined stages passed 111, 111 and 113
  lowering tests respectively, rust_fmt checks and clippy for cairo-lang-lowering.
  Release builds include cairo-compile, cairo-test, sierra-compile and
  starknet-compile. Rebuild each arm with the pinned compiler source,
  dependencies and host toolchain. Local executable fingerprints depend
  on the precise build environment.

## Replay

Run from the challenge root. Offline review includes the Lean checks.
The rebuild command also verifies fresh artifacts, mutation tests and
the focused release checks. Timing a fresh interleaved trial requires macOS.
The original receipts remain immutable.

```sh
python3 rounds/persistent/review.py
python3 rounds/persistent/review.py --rebuild
python3 rounds/persistent/run.py /tmp/compiler-memory.json
python3 rounds/flow/core.py /tmp/memory-core.json --baseline elisionrun/arrayproof --candidate elisionrun/persistent
python3 rounds/language/examples.py /tmp/memory-language.json --application --baseline elisionrun/arrayproof --candidate elisionrun/persistent
```
