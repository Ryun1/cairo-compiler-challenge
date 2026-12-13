# First joint compiler gate

Before measuring, integrate individually tested linear witness reuse
14110cb39, arithmetic regions 19b5e46f3, verification elision 4126d9119
and the opt-in division forest 8a3d3542e over fbf9cda82. Keep comparison
with the last cumulative release f8bc09b8f and separate the canonical
and opt-in backends. Do not add independent percentages. Expect the
large savings for billing and settlement to persist without extra
failures when passes interact. Check all library and Starknet counters,
negative paths, changed classes, a broad random arithmetic differential,
the cost of fresh staking builds and a downstream compile. Retain any
regression. No deployment or end-to-end proving claim. Track exposed
compiler API changes and preserve historical snapshot failures separately.

## Measured result

First combined candidate 359688554, ordinary backend. Baseline f8bc09b8f is
the prior fork, so the comparison includes earlier optimizations and
does not isolate the last merge. Apple M4 Max, macOS 15.3.1, Rust 1.97.1.
ABBA release runs used one Rayon thread except for the Scarb thread matrix.
Both observations matched on each VM run. Full repeats of the 146 application
and language examples and 37 account tests matched the first comparisons.

| Workload | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| 96 invoice lines with tax | 5,996 → 2,727 | 1,633 → 480 | 723,410 → 306,200 |
| 96 packed words | 5,706 → 3,210 | 1,537 → 769 | 678,090 → 374,730 |
| ERC20 transfer test | 350 → 321 | 26 → 20 | 256,190 → 244,770 |
| Storage array | 698 → 591 | 91 → 76 | 461,200 → 388,700 |
| SHRiNCS SHA-256 | 3,125,359 → 1,494,011 | 506,513 → 192,931 | 4,340,622,515 → 4,106,312,719 |
| SHRiNCS BLAKE2s | 462,057 → 376,841 | 82,814 → 60,499 | 61,744,950 → 51,120,490 |

26/59 language and 19/87 Starknet tests improved on steps, none regressed.
80/738 active core tests improved and one regressed. Debug formatting
used 103 extra steps, 165 extra holes and 19,190 extra estimated gas.
Five core tests increased holes. The account tests include setup, a
constructor, one validation and assertions. SHA still uses 4,524 block
syscalls. These costs are test-runner observations. Proving time, network
fees, acceptance limits and liveness at fixed gas limits remain unmeasured.

All seven separately compiled contracts preserved ABI, selectors and
compatibility status. SHA Sierra size rose 32,424 → 32,831 felts even as
CASM shrank 40,486 → 35,530 words. The BLAKE contract fell 45,074 → 36,019
words. The compiled hashes of both accounts and ERC20 changed. Review
deployments and class allowlists accordingly.

The 20 built-in compiler fixtures were independently regenerated. Only
two changed. The checked-in files match be2120f8b before sharing strict
constant stores. The next change ff49ec253 accounts for the 1,498 → 1,496
word maximum entry point and 23,407 → 23,103 word coverage contract.
d83ac0f5c threads Option through closed joins and further cuts coverage
to 22,935. The generic libfunc set, ABI and entry points stayed intact.
Compiler fixture commits 883c12009 and 9a084da44 on top of 3f17988a1
retain the exact programs independently regenerated at 359688554.
All 117 Starknet and class tests passed there. Two other test groups
showed shared constants in Poseidon and Fibonacci, and reuse of duplicate
bitwise operations in gas examples. Added three distinct-operand controls
to keep double charging covered. All 112 end-to-end and example tests passed.

Staking compiled to 84,417 instead of 84,889 Sierra statements and
78,067 instead of 78,880 CASM text lines. Scarb resolved 35 local Cairo
crates in each build. Across 16 runs, fresh, repeated, edited and clean
edited builds agreed for each revision at one and four threads. The
edited module changed both artifacts. Four-thread median fresh time was
392.88 → 355.26 ms. One-thread time was 571.85 → 579.74 ms. The staking
control also varied. Concurrent builds preclude a latency conclusion.

## Reproduction

Run `python3 rounds/integration/review.py` to check the receipts. Use
the source worktrees previous and cohort at the pinned commits with
the same release profile as rounds/flow. Link classes, signature and
staking drivers with `rounds/flow/link.py`. Run language/examples.py
with --application, flow/signature.py, global/compile.py and flow/core.py
with --baseline previous --candidate cohort and fresh output paths.
Run language/staking.py NEW_DIRECTORY previous cohort and this directory's
consumer.py and artifacts.py with new output paths for independent builds.
The latter uses the stage worktrees named in artifacts.json. The broader
[generated differential](../differential) compares the next integrated
compiler 3f17988a1 against the same baseline.
