# Combined release after signed regions and packed comparisons

Before measurement. Integrate the monotone arithmetic proof and unequal
offset byte comparison on the assembly compiler. The primary question
is whether their savings survive real interactions with earlier passes.
Use the previous release as a cumulative comparison for ordinary Cairo,
including applications, core, conversion, algebra, serialization,
effects and class builds. Check the same programs against the assembly
tree when needed to isolate regressions. Keep all defaults and record
failure-path, bytecode-size and early return costs even when the main
metric improves. Require repeated identical interleaved receipts and
the independent instruction and source comparison in assemblycheck.
These measurements cover VM and artifact resources. No end-to-end
proving-time inference is intended.

## Staking

Before running this external control, use the unmodified full staking
scenario in the Cairo bench harness. Compare canonical and original
Sierra hashes plus CASM hashes, functions and artifact sizes. Count
CASM text lines and bytes separately from executable words. Repeat ABBA
twice offline. Do not infer execution cost from whole-program text.

## Results

Local candidate af2058f56c179ff71c60c061ea736c0134499f9f against
f8bc09b8fd32a6452fe9d41485df1f833f7223a9, Apple M4 Max,
macOS 15.3.1, Rust 1.97.1, release, one Rayon worker. The name of
this directory identifies the experiment. It does not imply that the
compiler as a whole has been formally verified.

The repeat matched all 24 interleaved ABBA suites exactly. Across
6,151 cases, 4,824 used fewer steps and 144 used more. Range checks
fell in 4,546 and rose in 42. Holes fell in 2,892 and rose in 123.
Estimated gas fell in 5,221 and rose in four. These selected cases
include extensive boundary tests for the changes being evaluated.
They do not estimate the distribution of users or transactions.

| Group | Steps | Range checks | Estimated gas | Cases with lower / higher gas |
|---|---:|---:|---:|---:|
| 87 unmodified Starknet tests | 178,357 → 168,576 | 13,714 → 13,443 | 66,304,084 → 65,038,754 | 25 / 0 |
| 59 generated language cases | 82,832 → 59,116 | 11,201 → 6,908 | 9,270,610 → 6,463,870 | 32 / 2 |

The invalid byte range rose from 8,950 to 24,410 gas, a single
movement from 7,580 to 7,720 and empty transfer and record batches
from 5,370 to 6,110 and 3,870 to 3,970. The separate 738-test core
ABBA reduced gas in 109, steps in 107 and range checks in 71. None
increased in core. Five used more holes. Three print tests are excluded.
Scoped Clippy and 604 Rust release tests passed including examples
and end-to-end compiler tests.

ERC20 per-transfer cost fell from 350 to 308 steps and from 256,360
to 243,620 estimated gas. Read, write, event and contract call counts
matched. SHA-256 account validation including test harness, deployment
and assertions fell from 3,125,359 to 1,493,344 steps and 4,340,622,515
to 4,106,245,809 estimated gas with 4,524 hash calls on both revisions.
For BLAKE2s the comparison was 462,057 → 376,174 steps and
61,744,950 → 51,053,580 gas. Seven classes kept ABI, selectors
and compatibility results. Changed CASM changes compiled class hashes.
The full staking workload increased functions from 534 to 535 while
statements fell from 84,889 to 84,555 and CASM text lines from 78,880
to 78,176. Staking did not execute in this test.

## Replay

Run `python3 rounds/certified/review.py` and
`python3 rounds/certified/staking.py` from the challenge root. See
assemblycheck for the separate isolated-versus-combined comparison.
To regenerate, use the listed release trees as previous and certified.
Follow assembly's procedure for each source in SUITES with
`--baseline previous --candidate certified`. Link class and account
drivers using link.py with an unused output filename. Invoke
staking.py with `--build` in a clean destination before using
flow/runtime_staking.py. Run the four flow consumers with
`--candidate certified`. The historical scaling command saves its
receipt before reporting a read cost change, which review.py explicitly
compares to the prior integrated receipt.
