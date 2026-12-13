# Language-wide scorecard

Compare the last compiler before the proof-aware rounds, f8bc09b8f in
workspace/previous, to the cumulative compiler. This isolates the work
since that point on identical library sources. Keep per-pass comparisons
separate. Interleave release builds A B B A on the same host. Verify the
source identities, two equal results per arm, successful tests, and exact
syscall counts. Preserve unchanged cases and counter tradeoffs. Treat any
changed behavior as a failure. Do not sum synthetic and real applications.
Separate the core library by source module and show the distribution of
steps, estimated gas, holes and builtin use. Totals are one invocation per
test, not a model of user traffic or proving time. Run the unmodified 87
Starknet tests alongside. Expect some large arithmetic gains and many
unaffected cases. Check adverse effects in strings, collection iteration,
dictionaries, generics, serialization, storage, token transfers and branchy
control flow. Track end-to-end compiler latency on the pinned staking
project separately from program execution and generated size. Require
a same-build control and repeated interleaved timings before speed claims.
No changes to the judge, existing benchmark cases, or scoring.

The initial example smoke test identified two oracle errors. Cairo bool
deserialization maps every nonzero value to true, including 2. Also, a
binary search among duplicate keys may return an index other than the first.
Check the nonzero case and use distinct keys for the search oracle. The
comparison below uses the corrected generator for both arms.

## First cumulative checkpoint

Baseline `f8bc09b8fd32a6452fe9d41485df1f833f7223a9`, candidate
`d83ac0f5cefea612bf988caff826020e99ce5b14`. Corelib and the Starknet
tests have identical sources. On the Apple M4 Max with 14 logical cores,
macOS 15.3.1, Rust 1.97.1, one Rayon thread, the two ABBA runs for
the 59 examples and 87 tests agree byte-for-byte, as does the A/A
control within arms. The separate corelib ABBA passed all 738 active
tests in each arm, with three printing tests ignored in both.

| Suite | Fewer / equal / more steps | Lower / equal / higher estimated gas |
| --- | ---: | ---: |
| Generated ordinary Cairo | 23 / 36 / 0 | 23 / 36 / 0 |
| Compiler's Starknet tests | 19 / 68 / 0 | 19 / 68 / 0 |
| Corelib | 67 / 670 / 1 | 68 / 669 / 1 |

The examples cover 14 patterns at 0, 8, 32 and 96 elements and three
serialization boundary cases. Input setup and assertions are included.
These are small programs written for the comparison. Their costs are
distinct from the compiler's existing test suite.

| Workload | VM steps | Range checks | Estimated gas |
| --- | ---: | ---: | ---: |
| 96 line items with rounded tax | 5,996 → 2,727 | 1,633 → 480 | 723,410 → 306,200 |
| Unpack 96 words | 5,706 → 4,926 | 1,537 → 1,534 | 678,090 → 599,880 |
| 96 dictionary updates | 5,646 → 5,454 | 689 → 689 | 629,010 → 609,810 |
| 96 byte checksum | 10,111 → 10,093 | 1,339 → 1,339 | 1,167,660 → 1,165,860 |

The existing storage-array test fell from 698 to 591 steps and from
461,200 to 388,700 estimated gas. The entire ERC20 transfer test fell
from 350 to 321 steps. This includes setup and assertions. Many loops
were flat, including signed accumulation and indexed traversal. Debug
formatting in corelib rose from 11,049 to 11,152 steps and added 165
holes. Five core tests gained holes and 14 lost holes. The review prints
all modules and preserves every per-test delta in the receipts.

The pinned staking project compiled to 84,590 Sierra statements from
84,889. CASM text shrank from 2,429,121 to 2,398,778 bytes. Text size
does not establish runtime savings. Two timing comparisons showed
opposing median pairs of +6.55% and −4.41%, then −2.29% and −5.54%.
The A/A control spread was larger (+22.72% and −14.40%) during concurrent
host builds. No compilation speedup established.

## Reproduction

Use the release setup in [the flow round](../flow/REPLAY.md) with the
previous and enumjoin worktrees and its pinned staking sources.
`review.py` also accepts a directory containing another compiler pair's
one.json, two.json and core.json for these identical workloads.

```sh
python3 rounds/language/review.py
out=$(mktemp -d "$PWD/results/language.XXXXXX")
for tree in previous enumjoin; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-staking staking.rs
done
for pair in control:previous one:enumjoin two:enumjoin; do
    python3 rounds/language/examples.py "$out/${pair%:*}.json" --baseline previous --candidate "${pair#*:}" --application
done
python3 rounds/flow/core.py "$out/core.json" --baseline previous --candidate enumjoin
python3 rounds/language/staking.py "$out" previous enumjoin
python3 rounds/language/staking.py "$out"
```
