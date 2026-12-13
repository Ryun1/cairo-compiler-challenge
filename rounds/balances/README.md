# Checked balance updates

Explore general unsigned u256 additions and subtractions on compiler
baseline 27aaeb132ccae23c08b6ce4db3dcca5d04576d08. Before measuring, the
working hypothesis is that balances combined with narrow amounts need
no full-width high-limb arithmetic on the common path. Preserve low
carry and borrow, high overflow and underflow, zero amounts, exact panic
payloads, branch order and observable effects. Validate ordinary batch
transfers from the shared language suite, mixed width and full-width
controls, and the actual Cairo Starknet ERC20 application. Use existing
Sierra and VM rules with no storage, contract or tariff changes. Require
A/A and paired ABBA release counters, emitted-code checks and Lean
arithmetic evidence.

## Full-width pass

The earlier compiler already avoids high arithmetic on the no-carry
path for a one-word amount. Full-width updates still computed a Boolean
for high overflow, evaluated the low limb, then tested that Boolean.
Under a bounded, single-entry region of total integer operations, the
known failure path can go directly to the same closed terminal block.
Both possible exits of the skipped computation must agree, the enum
tag must have one use and neither variant payload may be consumed.
Application calls, storage, events, nonlocal failure data, effects,
cycles and unrecognized operations prevent the bypass. The success
path retains all limb checks. Failure still uses its original panic.
No new Sierra instructions or changes to the VM, corelib or tariff.

Compiler `e30c07e3c3ed2030d4c8e56f7342ac3b55a16166` replayed on
`27aaeb132ccae23c08b6ce4db3dcca5d04576d08` to tree
`36a7eff023caaa37dbd8c3d9a178b8079e04f2e4`. Scoped Clippy and formatting
passed as did 92 lowering and 14 compiler tests. Two focused ABBA
passes agreed exactly and a same-build run was stable. Two paired
release passes through the 59 language examples and 87 Starknet tests
also agreed exactly. Apple M4 Max with 14 logical cores, macOS 15.3.1,
Rust 1.97.1 and Lean 4.36.0 with one Rayon thread for the release tests.

| Case | Steps | Memory holes | Estimated gas |
| --- | ---: | ---: | ---: |
| 30 full-width checked transfers and independent assertions | 2,018 → 1,530 | 386 → 326 | 243,200 → 200,600 |
| Compiler ERC20 zero-amount library test | 321 → 307 | 74 → 72 | 244,770 → 243,350 |
| Deployed ERC20, three nonzero transfers and state and event checks | 3,073 → 3,031 | 482 → 476 | 1,730,990 → 1,726,730 |
| Deployed ERC20 with allowance and transfer_from | 1,790 → 1,769 | 287 → 284 | 1,197,160 → 1,195,030 |
| Compiler multi-component flow test | 832 → 818 | 150 → 148 | 705,910 → 704,490 |

Nine of 11 focused tests improved. Observed overflow tags and logging
before failure retained their costs. Two of the 146 broad tests improved.
No observed increases. The stock ERC20 test still used 20 range checks,
two Pedersen operations, four reads, four writes and one event. Syscall
counts were unchanged throughout. The contract tests actually deploy
the compiler's unmodified ERC20 in the local runner and check cross-limb
borrow and carry, transfer to self, balances, emitted data, allowances,
failed call payload and absence of writes visible after failure.
These are local execution counters including test setup and assertions.
Estimated gas does not measure fees or proof generation.

The original ERC20 class compiled to 1,611 Sierra words from 1,677 and
4,613 CASM words from 4,703, with identical ABI, 11 external selectors,
constructor selector and successful version compatibility checks. Its
compiled class hash changed. The shared 96-item batch transfer remains
at 3,504 steps because it has no deferred high-overflow Boolean.

`ShortCircuit.lean` proves the bypass for a pure finite region model
and the full two-limb overflow predicates. The Lean proof assumes the
Rust pass identifies valid pure regions and closed continuations.
The Sierra files independently confirm both tag tests disappear in the
transfer example and checked limb arithmetic and panic payloads remain.
This does not verify the Rust matcher or the whole compiler.

## Reproduction

Keep the challenge base in `workspace/base` and clean release compilers
in `workspace/elisionrun/products` and `workspace/elisionrun/balances`.
Use new paths when measuring.

```sh
python3 rounds/balances/review.py --rebuild
python3 rounds/balances/bench.py workspace/check-aa.json --candidate elisionrun/products
for name in first second; do
  python3 rounds/balances/bench.py workspace/checked-"$name".json
  python3 rounds/language/examples.py workspace/full-"$name".json --application \
    --baseline elisionrun/products --candidate elisionrun/balances
done
python3 rounds/balances/check_contract.py --write workspace/erc20-new.json
```
