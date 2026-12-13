# Cross-pass testing with user-visible outcomes

Before measurement. Combine widening, the one-split difference,
conserved transfers and the more precise loop policy on the
managed-snapshot branch. Use contiguous and interrupted arithmetic,
guarded pricing, mixed-width near-limits, signed and unsigned
operations, data-dependent early returns, checked amounts, debit
before credit, and decoding in the same compiled modules. Test exact
panic payloads with an independent integer interpreter. Include
equal-value aliases, deterministic seeds and reproducible originals.
Use an A/A group, then 1,024 ABBA groups each containing 64 tests.
Record counter changes on both failure and success. The fixture mix
measures coverage and interactions, never production prevalence.

Recheck the pinned ERC20 and class artifacts, compiler tests and core
after composition. No public API, semantics or gas model change intended.

Compare the pinned offline Scarb probes under the two compilers in
eight interleaved ABBA cycles, including fresh and edited source at one
and four threads. Keep the exact hashes for each compiler, wall and
CPU measurements and sizes. Compiler signature checks and the stress
campaign are running on the same machine. Treat any timing differences
as exploratory, particularly small changes.

## Composed result

These are differences between two development revisions of the fork,
f8bc09b8f and dd1a93fa7. Apple M4 Max, macOS 15.3.1, Rust 1.97.1,
one Rayon thread for VM probes. Repeat ABBA results matched exactly.
The control and randomized experiment have their own review below.
Each suite counts complete test functions including data construction
and assertions. Summing once per test describes this suite only.

| Set | Steps | Memory holes | Range checks | Estimated gas |
|---|---:|---:|---:|---:|
| 59 ordinary programs | 82,832 → 67,901 | 1,919 → 1,290 | 11,201 → 8,211 | 9,270,610 → 7,536,740 |
| 87 original Starknet tests | 178,357 → 168,447 | 9,687 → 8,548 | 13,714 → 13,434 | 66,304,084 → 65,049,224 |

57 of those 146 tests improved on both steps and gas. Two empty
inputs regressed, batch transfers by 6 steps and 740 gas and records
by one step and 100 gas. A flag example needed one extra range check.
On 738 core tests, 104 improved steps and 106 improved gas. None
increased either counter. Three increased memory holes.

On the 96-item invoice in the ordinary suite steps fell from 5,996
to 2,727. The separate quantity × price and division suite's largest
checkout uses 2,829 steps vs 17,784 and 480 range checks vs 4,511.
Short paths can lose. In the 420 converted cases, 120 short debits
use 100 or 200 more gas. In the transfer cases the worst gas increase
was 1,740 on an early failure. Three of 53 decode cases regressed
by up to two steps. See review.py for distributions for each family.

At the contract boundary, repeated transfers cost 308 rather than
350 steps per additional call, 243,620 vs 256,360 gas, with six
fewer range checks and two fewer Pedersen instances. Storage calls
and events agree. The two captures have identical samples to
rounds/pipeline. The legacy scaling script writes a receipt and then
rejects the changed repeated-read cost. The review here checks both
captures against those inspected pipeline samples. Repeated reads
fall from 166 to 153 steps. ERC20 bytecode goes from 4,795 to 4,613
words. The three counters and storage maps retained their sizes.

The SHA-256 SHRiNCS harness, including deployment and assertions,
uses 1,493,356 steps vs 3,125,359 and 192,931 range checks vs 506,513.
All 4,524 SHA block calls remain. Gas changes much less, from
4,340,622,515 to 4,106,247,219. Serialized Sierra grows 1.26% even
as bytecode falls from 40,486 to 35,540 words. BLAKE2s uses 376,186
vs 462,057 steps, 51,054,990 vs 61,744,950 gas, and 36,029 vs 45,074
words of bytecode. These counters do not measure prover time or fees.

The downstream offline Scarb project produced identical results
within each revision across all eight ABBA cycles. Fresh CASM file
size was 9,038 → 7,180 bytes and edited size 9,441 → 7,583.
Fresh Sierra JSON was 83,726 → 68,873 bytes. One-thread medians
in ms for fresh/edit were 578.39/209.85 → 564.95/202.27, four-thread
366.27/202.15 → 356.57/205.23. Mixed timing results on a busy host
are insufficient evidence of a build speedup.

## Reproduction

Run `python3 rounds/commerce/review.py`. It regenerates inputs,
pins the compiler trees and reviews the receipts. Rebuild with
locked release cairo-test binaries in workspace/previous and
workspace/commerce. For the suites in SUITES, pass a fresh output
path and `--baseline previous --candidate commerce`, also adding
`--application` for language. Run the flow signature, scaling and
core drivers and global/compile.py with the same revisions and the
adapters described in rounds/pipeline. Run consumer.py with a new
path for the eight offline Scarb cycles. Formatting, scoped Clippy
and 583 Rust tests passed across filesystem, semantic, lowering,
compiler, Sierra generation, Sierra to CASM, Starknet, classes and
integration. Core and serialized class checks use one ABBA cycle.

Run stress.py with `control` or `experiment` followed by a new output
directory. replay.py reviews the independent randomized experiment
once archived. Keep the original binaries pinned during sampling.

## Independent mixed-program run

The archived 1,024 seeds cover 65,536 generated tests. The two
compilers agree with the integer oracle including 33,132 exact
expected panics. Each seed ran in ABBA order. On the 32,404
returning cases, total steps fell 5,142,388 → 3,960,243 and gas
565,725,190 → 442,681,990. On failure paths steps fell
3,429,603 → 2,992,407 and gas 476,257,020 → 355,350,190.
These totals depend on this generator's case mix.

There were 18,912 faster and 2,798 slower returning cases by steps,
with 17,776 cheaper and 4,712 more expensive by gas. Among panics,
9,063 used more steps and 7,513 more range checks. Interruptible
debits regressed on panic steps in aggregate (210,452 → 226,922).
Inspect seed 214419 case 25 for a success regression of 43 → 61
steps and 213899 case 1 for a panic from 63 → 105. Signed controls
were flat. Run `python3 rounds/commerce/replay.py` to independently
regenerate sources and review the archived counters. This tests the
commerce revision only, before later signed and cursor work.
