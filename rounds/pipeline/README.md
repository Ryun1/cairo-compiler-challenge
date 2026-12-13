# Composition after independent qualification

Before measurement. Combine the checked debit region, specialized
formatting fix, grouped metering and the guarded span and chunk backends
on verified ledger e083a5c05. The new backends must stay off by
default. No contract image is presumed correct solely because it
passes a hash update. Check all changed image inputs, public interfaces
and policy selection. Include A/A, interleaved application, core,
arithmetic, signed and failure cases. Screen all 87 Starknet tests for
sensitive gas expectations. Use an independent check of compile-visible
effects across mixed inputs and actual class artifacts. Preserve
negative cases and only claim gains on observed workloads.

Repeat the earlier ERC20 scaling comparison with calls at 0, 1, 2,
8, 64 and 256 operations and read-only balances as a separate control.
Compare marginal steps, gas, writes, reads, events and hashes. Retain
any non-linear effects or intercept changes.

## Default release measurements

Against the earlier fork f8bc09b8f, the integrated 07fe781fb uses the
default Sierra target. Release build, Apple M4 Max, macOS 15.3.1, Rust
1.97.1, one Rayon thread. All program comparisons are ABBA, repeated
twice with identical observations except the single ABBA core run.
The unchanged core and language tests serve as controls as well as the
separate A/A checks in the individual rounds. No VM or corelib change.

| Workload | VM steps | Estimated gas | Range checks |
|---|---:|---:|---:|
| 59 ordinary language examples | 82,832 → 72,671 | 9,270,610 → 8,037,690 | 11,201 → 8,335 |
| 87 unmodified Starknet tests | 178,357 → 168,447 | 66,304,084 → 65,049,224 | 13,714 → 13,434 |
| Checkout of 96 priced items | 17,784 → 2,829 | 2,116,120 → 316,410 | 4,511 → 480 |
| ERC20 transfer, marginal | 350 → 308 | 256,360 → 243,620 | 27 → 21 |
| Additional balance query after first | 166 → 153 | 112,870 → 111,540 | 14 → 14 |
| SHRiNCS SHA-256 validation test | 3,125,359 → 1,494,011 | 4,340,622,515 → 4,106,312,719 | 506,513 → 192,931 |
| SHRiNCS BLAKE2s validation test | 462,057 → 376,841 | 61,744,950 → 51,120,490 | 82,814 → 60,499 |

54 of the 146 ordinary and application cases improved and 92 were
unchanged. No increased counters in that group. Of 738 core tests,
103 improved steps, 105 improved gas and three gained memory holes.
The accounting cases deliberately include early failures. Nine early
u256 additions and thirteen debit failure paths take more steps.
Two additional converted debit cases add 800 estimated gas each.
See [the investigation](../converted). Some formatting and arithmetic
fixtures add memory holes. Review prints every such regression. No
changed syscall counts. All 4,524 SHA block calls remain. Validation
tests include setup, deployment and assertions. Costs refer to local
execution and runner estimates, with no production weighting.

The scaling application calls the deployed ERC20 at 0, 1, 2, 8, 64
and 256 transfers or balance reads. Each transfer still has four reads,
four writes and one event. Marginal Pedersen uses fall from four to two.
The transfer setup drops from 686 to 679 steps. The first balance read
adds 147 steps to the same 395-step setup in both arms. Including setup,
256 reads cost 42,872 → 39,557 steps. The historical scaling reviewer
stops on a change to read counters after writing the raw file. Both
repeats reached that guard. The local reviewer checks the exact first
read separately and verifies the slopes for all later observations.

For the ERC20, SHA-256 and BLAKE2s contracts, compiled words changed
4,795 → 4,613, 40,486 → 35,530 and 45,074 → 36,019 respectively.
SHA serialized Sierra words increased 32,424 → 32,831. ABI and selectors
are unchanged, but compiled hashes change. See classes.json and the
separate component proofs. There is no whole-compiler verification claim.

## Reproduction

Run `python3 rounds/pipeline/review.py` in the challenge root.
Use the same pinned binaries as the ledger round and build the
candidate from 07fe781fb. For fresh outputs pass paths outside these
receipts to the generators named in review.py (balances/bench.py for
balances) with `--baseline previous --candidate pipeline`. Add
`--application` for language. Use flow/scaling.py with only
`--candidate pipeline` and the qualification above. Use the same
linking procedure as [ledger](../ledger) to run flow/signature.py,
global/compile.py and flow/core.py. Scoped Clippy and rust_fmt passed.
565 release Rust tests passed across semantic, compiler, lowering,
Sierra generator, Sierra to CASM, Starknet, Starknet classes and tests.
