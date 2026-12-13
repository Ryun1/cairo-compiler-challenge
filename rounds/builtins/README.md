# Where does a contract need Pedersen?

Inspect the final CASM external entry point builtin declarations for each of the
seven existing class fixtures on the pinned compiler and the branch candidate.
Expect dynamic map operations to require Pedersen even if their source function
never names it. Compare with flat storage. Match function names by the Starknet
selector, refuse ambiguous joins and retain all external entries. A declaration
is a static requirement, not an invocation count. No deployment or network.

## Result

The upstream pin `5972a12ed` and optimizer `3032f7e9b` agreed on every
external selector and builtin list. [Complete declarations](entries.json)
cover 43 entries across seven compiled variants. This counts entry points
per build, including repeated counter interfaces. Constructors and L1 handlers
are excluded.

| Class | Declares Pedersen | Does not declare Pedersen |
|---|---:|---:|
| Cairo ERC20 | 7 | 4 |
| Jezero storage maps | 6 | 0 |
| Counter, Starknet | 0 | 4 |
| Counter, BLAKE2s | 0 | 4 |
| Counter, BLAKE3 | 0 | 4 |
| SHRiNCS SHA-256 account | 0 | 7 |
| SHRiNCS BLAKE2s account | 0 | 7 |

Balance and allowance lookups, approvals and transfers require Pedersen.
The ERC20 name, symbol, decimals and total supply getters do not. The
[runner results](../global/one.json) independently show two Pedersen builtin
uses during the ERC20 transfer test on the optimized compiler. A zero in
this table does not qualify a class for any particular network.

## Where the coupling lives

Paths below are relative to the Cairo source tree.

- `crates/cairo-lang-starknet/src/plugin/entry_point.rs` generates Serde
  calls. `crates/cairo-lang-starknet/src/contract.rs` derives selectors with
  starknet_keccak. Neither step needs Pedersen for standard value types.
- `corelib/src/starknet/storage.cairo` initializes a Pedersen hash state and
  feeds key components to it. A custom key may also explicitly implement
  Hash for that state. `corelib/src/hash.cairo` supplies a Pedersen-based
  LegacyHash implementation.
- `crates/cairo-lang-sierra/src/extensions/modules/pedersen.rs` declares a
  dedicated builtin and libfunc. The costs and code generation live in
  `crates/cairo-lang-sierra-gas/src/core_libfunc_cost_base.rs` and
  `crates/cairo-lang-sierra-to-casm/src/invocations/pedersen.rs`.
- The test runner uses a Pedersen chain in
  `crates/cairo-lang-runner/src/casm_run/contract_address.rs`.
- On the research fork, `crates/cairo-lang-lowering/src/optimizations`
  additionally recognizes key derivations in config.rs and folds constant
  Pedersen calls in const_folding.rs. The pin lacks those two optimizations.
  An alternative storage implementation needs distinct semantics before
  folding. Scanning a finished artifact cannot detect an already folded slot.

For reproduction use the worktrees in [the branch experiment](../global/README.md)
and run the following from the challenge root. Both compiler revisions must
be clean. The driver extends the existing class harness in a temporary directory.

```sh
out=$(mktemp -d results/builtins.XXXXXX)
python3 rounds/builtins/inspect_classes.py "$out/entries.json"
cmp "$out/entries.json" rounds/builtins/entries.json
```
