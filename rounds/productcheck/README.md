# Require exactly one of three product implementations

Before correcting a stale compiler assertion at 077c9d25b.
The current two-way assertion requires every legal product to use
either bounded_int_mul or a u128 multiplication and matching verifier.
Inspect named Sierra and pin the third implementation only where the
product can exceed u128 while staying strictly below the field prime.
Check that larger products still use the full verifier, each relevant
missing capability falls back, an in-range product keeps the cheaper
implementation, and observing both limbs never suppresses required
checks. Run the compiler suite on its own branch. No replacement of
a failed assertion by a wildcard.

## Outcome

Named Sierra on 077c9d25b showed felt252_mul followed by
u128s_from_felt252 on mixed u64 and u128 and the first multiplier
above the u128 result boundary. The compiler test now requires
exactly one strategy and checks both limbs, along with a full
u128 by u128 negative control. Removing each of five relevant
capabilities separately forces the full implementation for the
mixed input. The pre-existing in-range controls remain in place.
The comparison point had one failing assertion in the compiler
suite. The test-only patch 9e3ad2090 resolves it without changing
compiler behavior. It serves as the immediate parent for the
lastedge and rematerialize experiments.

Run scripts/rust_fmt.sh, scripts/clippy.sh -p cairo-lang-compiler and
```
cargo test --no-fail-fast --release --locked -p cairo-lang-compiler -p cairo-lang-filesystem -p cairo-lang-lowering -p cairo-lang-semantic -p cairo-lang-sierra-generator -p cairo-lang-sierra-to-casm -p cairo-lang-starknet -p cairo-lang-starknet-classes -p cairo-lang-runner -p cairo-lang-syntax -p cairo-lang-parser --lib
```
All 625 library tests passed on the patched checkout. This checks
selected Sierra operations. For independently checked arithmetic
and bytecode refer to the limbprices and divisioncheck experiments.
