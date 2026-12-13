# Checkout, transfer and settlement

Incorporate early arithmetic failure e30c07e3c, two-state tail calls
dfe79e040 and u256 region selection 8f11aed72 into 7778a7e5c. Test
the combined branch against the previous fork f8bc09b8f. Compare typed
checkout pricing, the unmodified ERC20 application, deployment with
actual nonzero transfers, boundary failures, a batch with evolving
balances, ordinary loops, interleaved carries in u256 regions, account
validations, all active library tests and separately compiled contract
artifacts. Retain every counter change. Check ABI, selector, storage
and event parity wherever the underlying driver observes them. No opt-in
loop or CASM backends. Preserve golden failures independently if encountered.

## Results

Compared f8bc09b8f to 31eece534 on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread, alternating ABBA. Two identical ABBA
captures for each execution suite below except core, which has one.
Charges are estimates in the test runner. These results include the
test scaffolding, with no wall-time, network-fee or prover-time claim.

| Workload | Steps | Estimated gas | Range checks |
|---|---:|---:|---:|
| 59 ordinary language examples, one of each | 82,832 → 72,671 | 9,270,610 → 8,037,690 | 11,201 → 8,335 |
| 87 unmodified Starknet tests, one of each | 178,357 → 170,152 | 66,304,084 → 65,267,334 | 13,714 → 13,645 |
| ERC20 transfer in that suite | 350 → 307 | 256,190 → 243,350 | 26 → 20 |
| Deployment and checked transfers | 3,302 → 3,031 | 1,782,450 → 1,726,730 | 277 → 219 |
| 96 quantity × price entries with division | 17,784 → 2,829 | 2,116,120 → 316,410 | 4,511 → 480 |
| Repeated full-carry 16-input sums | 2,678 → 766 | 293,700 → 94,260 | 240 → 32 |
| SHA-256 account validation | 3,125,359 → 1,494,011 | 4,340,622,515 → 4,106,312,719 | 506,513 → 192,931 |
| BLAKE2s account validation | 462,057 → 376,841 | 61,744,950 → 51,120,490 | 82,814 → 60,499 |

The account tests include deployment, setup, one validation and assertions.
The SHA case retains all 4,524 block syscalls. The numerator and denominator
in every row include the same user code. The application and language
examples overlap with individual table rows. Do not sum them or interpret
a fixture mix as production traffic.

Of 146 ordinary and Starknet cases, 48 take fewer steps and the remaining
98 are flat. No counters rose. Of 738 active core tests, 86 take fewer
steps and one takes more. Debug formatting rose 11,049 → 11,152 steps,
4,017 → 4,182 holes, and 1,696,960 → 1,716,150 estimated gas. Four
other formatting tests gained holes. All 56 u256 tests reduce estimated
gas, but nine early failures take more steps and checks. The worst rises
from 72 to 108 steps. One full-carry test gains eight holes. Product
chains gain 80 holes and the runtime-input fixture gains seven. The
reviewer prints the full adverse movements for the arithmetic suites.

## Artifacts and checks

Seven independent classes retained ABI, selectors and compatibility.
Counter variants and storage maps retained identical hashes. ERC20
bytecode shrank 4,795 → 4,613, SHA 40,486 → 35,530 and BLAKE2s
45,074 → 36,019. SHA Sierra size rose 32,424 → 32,831. These three
classes change compiled hash.

Eight of the 445 Rust tests failed on their stored images. Rebuilding
all 20 fixture contracts twice on five revisions traced every difference
to e30c07e3c. None gained or lost generic libfuncs or changed ABI,
entrypoint mappings, builtin signatures or hint count. Total bytecode
fell 71,813 → 71,113 words against 7778a7e5c. Updated only the 22
existing changed artifacts and the associated compiled-hash fixture in
e083a5c05. All 445 tests then passed without the refresh flag, across
compiler, lowering, Sierra generation, Sierra to CASM, Starknet, Starknet
classes and the integration tests. Scoped Clippy and rust_fmt passed.

Run `python3 rounds/ledger/review.py` from the challenge root.
Rebuild in fresh output paths using the corresponding scripts named
in review.py, plus flow/signature.py, global/compile.py and flow/core.py,
each with `--baseline previous --candidate ledger`. Use release tools
and link the classes, signature and staking drivers with flow/link.py.
For fixture analysis use `python3 rounds/ledger/fixtures.py ROOT OUT`
with the pinned trees in fixtures.py. Run snapshots.py without arguments
for read-only verification. The proof and emitted artifact checks for
the constituent passes are in [balances](../balances),
[products](../elision/products) and [u256](../regions/u256).
