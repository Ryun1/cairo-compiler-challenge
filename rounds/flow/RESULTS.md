# Cairo compiler results on applications

The candidate for review is **perf/budget** at
`0068638b66b764fbbace91b2090c4d75f74df4ce`. The comparison here starts
from the **previous fork** at `f8bc09b8fd32a6452fe9d41485df1f833f7223a9`.
The fixed judge separately compares with upstream `5972a12ed`.
[Replay the comparisons](REPLAY.md) or [read the experiment log](README.md).

Measurements used an Apple M4 Max, 14 logical cores, macOS 15.3.1,
Rust 1.97.1 for the compiler and Lean 4.36.0. The Scarb consumer uses
its own pinned toolchain. Runs interleaved previous, candidate, candidate,
previous (ABBA). Each deterministic entry below represents both matching
observations of that build. Wall times are local, under concurrent load.
All execution costs are Cairo test runner counts and gas estimates. A live
fee also depends on the transaction and network. No proving was measured.

## Application costs

| Workload | VM steps, previous → candidate | Estimated gas, previous → candidate | Change in gas |
|---|---:|---:|---:|
| All 87 unmodified Starknet tests, one run each | 178,357 → 170,206 | 66,304,084 → 65,273,674 | −1.55% |
| Five additional payment and key tests | 26,494 → 24,609 | 19,495,700 → 18,728,260 | −3.94% |
| 64 nonzero transfers, included above | 22,839 → 21,047 | 17,030,130 → 16,305,650 | −4.25% |
| ERC20 transfer, upstream fixture | 350 → 322 | 256,190 → 244,870 | −4.42% |
| ByteArray write and read | 109,463 → 103,067 | 27,999,293 → 27,359,613 | −2.28% |
| Renamed storage paths | 257 → 125 | 198,960 → 147,410 | −25.91% |
| Storage array | 698 → 591 | 461,200 → 388,700 | −15.72% |

The 87 upstream tests include 17 improvements and 70 unchanged results.
The ByteArray test accounts for 6,396 of the 8,151 steps saved. Removing
it leaves 68,894 → 67,139 steps (−2.55%) across 86 tests. This distribution
matters when evaluating a project with different storage patterns.
All five added tests improved. No measured step, gas, builtin, hole or
syscall counter increased on these 92 tests. Repeated calls and effects
were retained. See [full counters](budget-vm.json), [second upstream
comparison](budget-cumulative.json) and [the totals script](summary.py).

The [payment test](payments.cairo) deploys the upstream ERC20 in the local
runner, pays the merchant and treasury 32 times each and checks balances
and supply. Pedersen calls fell from 260 to 132, range checks from 1,757
to 1,373. Both builds made 264 storage reads, 263 writes and 65 event
emissions. The compiler reuses a derived key while leaving the storage
operations alone. Static folding is specific to resolved core Pedersen.
It does not imply a corresponding saving for a different network hash.

### What an extra transfer costs

The [scaling run](scaling.json) and [repeat](scaling-repeat.json) used
0, 1, 2, 8, 64 and 256 calls. All five adjacent differences per call
agree in both builds. Each extra transfer, including loop and dispatcher
overhead, cost **350 → 322 steps** and **256,360 → 245,040 estimated gas**
(−8.00% and −4.42%). This excludes fixed deployment and final checks.
Hashes fell from four to two and range checks from 27 to 21. Each call
still read and wrote four cells and emitted one event. An initial check
incorrectly expected two writes. Each of the two u256 balances occupies
two cells. The corrected check retained the original raw measurements.

Repeated balance queries were unchanged at all six sizes. The first
iteration differs from the others, so no constant per-read cost is
reported. The complete 256-read workload used 42,872 steps in both arms.

## Jezero accounts

The [complete suites](budget-sig.json) use the unchanged Jezero contracts
at `43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb`. All 20 BLAKE2s and 17
SHA-256 tests passed, including rejection vectors. 26 improved and 11 were
unchanged. The numbers below cover test setup, the constructor, one call
to `__validate__` and the result assertion. They do not establish admission
under a network validation budget.

| SHRiNCS account | Steps | Range checks | Memory holes | Estimated gas |
|---|---:|---:|---:|---:|
| SHA-256 | 3,125,359 → 2,387,060 | 506,513 → 395,271 | 207,924 → 22,300 | 4,340,622,515 → 4,230,922,835 |
| BLAKE2s | 462,057 → 424,435 | 82,814 → 78,258 | 16,443 → 13,656 | 61,744,950 → 57,250,140 |

The compiler expresses division by an eligible positive constant using
Sierra's existing bounded integer operation. Its exact quotient and
remainder types supply witnesses for later conversions and a second
division. The SHA test still performs all 4,524 SHA block syscalls.
Saving 23.62% of steps saves 2.53% of gas there. BLAKE2s saves 8.14%
of steps and 7.28% of gas. Neither the signature scheme nor the Cairo
source was changed. These are SHRiNCS measurements only.

### Compiled contracts without test features

All seven [artifact comparisons](budget-classes.json) retained the ABI
digest and ordered selectors, passed Sierra deserialization and satisfied
the pinned compiler's default libfunc list. These are direct compiler
builds in edition 2024_07 with the test feature disabled. The three
counter layouts use explicit starknet, blake2s and blake3 features.

| Contract | Sierra field elements | CASM bytecode words | Compiled class hash |
|---|---:|---:|---|
| ERC20 | 1,691 → 1,677 | 4,795 → 4,703 | Changed |
| SHRiNCS SHA-256 | 32,424 → 33,793 | 40,486 → 40,371 | Changed |
| SHRiNCS BLAKE2s | 35,055 → 33,521 | 45,074 → 40,354 | Changed |
| Storage maps | 901 → 901 | 1,981 → 1,981 | Same |
| Counter, Starknet | 330 → 330 | 566 → 566 | Same |
| Counter, each Blake variant | 318 → 318 | 566 → 566 | Same |

BLAKE2s bytecode shrank 10.47%. SHA-256 Sierra grew 4.22% despite a
0.28% reduction in bytecode. Projects that pin compiled hashes must
review the new artifacts. Historical classes and network deployment
were outside this test.

## Compiler and Scarb

The [staking workload](budget-staking.json) uses the staking, OpenZeppelin
and Starkware Utils revisions pinned by Cairo's benchmark. Its Sierra
statements fell from 84,889 to 84,746. CASM text fell from 78,880 to
78,328 lines. Line counts measure emitted code and do not predict
execution on a particular transaction. The [Starknet test
program](budget-size.json) used 169,876 → 169,394 CASM instruction
words relative to the common compiler at `21f6122dc`.

The initial [direct edit comparison](direct.json) measured warm changes
to the shared ALPHA constant across 496 files. The median times for the
four positions in eight ABBA cycles were 214.83, 111.62, 112.70 and
218.04 ms. All eight cycles improved. The median paired ratio was 1.91×.
An [independent repeat](direct-repeat.json) produced 210.10, 108.45,
110.76 and 211.41 ms with a median paired ratio of 1.94×.
All 16 paired cycles improved across the two runs. The previous driver
was relinked from the same source between runs. Its executable hash changed,
and both fresh output sequences matched across runs.
The clock covers reading all files through compilation to in-memory Sierra.
Each compiler's 13 outputs were checked against fresh databases.
**Clients must opt into validated snapshots** with `refresh_file_overrides`.
The old arm replaces the entire snapshot. Ordinary disk-only callers
do not receive this comparison's speedup automatically.

For context, [an intermediate build](whole.json) produced byte-identical
named Sierra on the unmodified Starknet project. Cold compilation took
4,809, 4,382, 4,403 and 4,750 ms in the four median positions (1.085×
over 24 cycles). The isolated known-stack test exceeded 300× at 32,768
updates, while that change by itself left full compilation near parity.
The 100× application target remains open.

The unchanged [fixed screen](budget-one.json) and [repeat](budget-two.json)
against upstream had 18 repeated improvement signals, zero repeated
regressions and eight signals to investigate. Those include four-thread
Scarb edit time. This screen covers a small consumer, without the validated
snapshot client. The judge is unchanged.

The [longer offline Scarb run](scarb.json) used the exact Scarb builds
from the previous and selected fork receipts in 16 ABBA cycles. It did
not establish a reliable reduction in build time. Four-thread edits
were faster in 9 of 16 cycles (median paired change −3.52%), fresh
builds in 8 of 16 (+0.99%). CPU for the four-thread no-change repeat
rose 6.72% with 12 of 16 slower cycles. The corresponding wall delta
was +1.73%. Each arm reproduced its prior canonical Sierra and CASM.

| Offline Scarb wall time, ms | Previous | Selected | Selected | Previous |
|---|---:|---:|---:|---:|
| Fresh, one thread | 762.50 | 821.01 | 758.08 | 757.79 |
| Edited, one thread | 237.76 | 247.05 | 243.98 | 242.56 |
| Fresh, four threads | 552.67 | 559.26 | 577.37 | 590.22 |
| Edited, four threads | 274.14 | 262.55 | 270.18 | 262.15 |

[Cold contract class generation](class-times.json) also changed little
over 12 ABBA cycles. This includes startup, Sierra, validation, CASM and
class hashing. Each of the 336 individual builds matched the expected
artifact for its own compiler. The table gives wall medians by position.

| Class build, ms | Previous | Selected | Selected | Previous | Median paired change |
|---|---:|---:|---:|---:|---:|
| ERC20 | 256.3 | 253.0 | 249.8 | 257.9 | −2.12% |
| Storage maps | 194.5 | 198.9 | 194.6 | 196.3 | −1.26% |
| SHRiNCS SHA-256 | 813.3 | 828.4 | 822.9 | 828.3 | −0.20% |
| SHRiNCS BLAKE2s | 763.0 | 748.0 | 749.7 | 763.0 | −3.16% |

## Limits and investigation log

* All 738 active [corelib tests](budget-core.json) passed. Three existing
  ignored printing tests stayed ignored. 33 tests improved and one was
  mixed. Debug formatting rose from 11,049 to 11,152 steps, from 1,696,960
  to 1,716,150 gas and from 4,017 to 4,182 holes. It saved one range check.
* [Nine storage boundary cases](budget-short.json) cover no iterations,
  one, two, odd, maximum and early exits. Returning before the first write
  rose from 123 to 125 steps and 27,630 to 27,830 gas. The empty loop
  was unchanged and seven paths improved. A broad [pairing pilot](pair-pilot.json)
  failed a dispatcher gas assertion. Pairing now requires direct storage I/O,
  a unique direct tail site, explicit gas edges and a small body.
* The [earliest storage build](runtime.json) saved more on nested vectors
  but increased memory holes in two cases. [Deferring hash evaluation](application.json)
  eliminated those regressions at the cost of 3.67% more CASM text lines
  in staking. Excluding specialized clones from folding brought staking
  below baseline. This relinquished one vector-push gain. The other 91
  application cases retain the same counters.
* [Pairing hash loops](hashloops.json) added memory holes and saved
  comparatively little. [Longer invariant chains](stress.json) increased
  holes in 6,144 generated tests. Broader [cast refinement](widths.json),
  [import filtering](diagnostics.json) and [CSE transport](transport.json)
  remain separate from the selected line.
* [49,152 generated cases](integrated.json) checked the earlier join and
  effect line through `78041d1f1`. 34,958 improved and none regressed.
  The first 2,048 seeds overlap the shorter stress run. They are counted
  once. [3,072 arithmetic cases](limb-stress.json) independently exercise
  24,576 Python-derived assertions on mixed narrowing and double splits.
  The [selected compiler replay](budget-stress.json) reproduced all
  3,072 outcomes and counters. 2,988 cases improved and 84 were flat.

## Assurance boundary

Lean checks individual rules for unsigned joins, guard reuse, loop motion,
ordered iteration effects, storage-key reuse, stack offsets, dependency
snapshots and arithmetic bounds. [Branches](budget-branches.json),
[limb splits](budget-split.json) and [residue extraction](budget-residue.json)
also check six restricted compiled fragments. Quotient and remainder hints
are arbitrary. The proofs show uniqueness and completeness under the
specified range checks and prime-field constraints. The checker rejects
mutations of the expected instructions. The mapping from instruction
templates to constraints requires human review. The Rust passes, general
VM, cryptographic primitives, gas and proof system are outside these
theorems. Independent upstream review is still required.

## Five-hour search closeout

The [search summary](findings.json) reached the 12:55:17 UTC cutoff.
On the first flow-sensitive compiler, 509 of 512 alternative or default
inlining thresholds failed at least one existing gas-sensitive test.
Two additional choices failed the resource or size criteria. Only the
existing threshold of 120 survived all six suites. No global threshold
change was adopted.

The same earlier compiler passed 61,512 generated comparisons with the
previous fork across 7,689 seeds, with 38,334 strict gains and zero cases
with a higher measured counter. These generated results are separate
from the application measurements and are not a workload forecast.
