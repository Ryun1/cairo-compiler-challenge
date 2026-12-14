# Inline checked ratios

## Plan before implementation

Base 900df2e9a036807b1b7c88a20866b99939d477c0 already admits
a small pure helper that computes a wide product, divides it,
and narrows the result to an Option. Extend this representation
to equivalent idiomatic inline expressions under the existing
VM, Sierra and target capabilities. In particular, study inline
`x.wide_mul(rate.into()) / total.into()` followed by a checked
narrowing, including checked unwraps. Preserve every use, panic,
side effect, zero behavior and evaluation order. Prefer declining
the plan when a full representation escapes. Require an exact
single-use division and continuation shape. Never change the
calculation to an overflowing u128 multiplication.

Reuse the constant and runtime arithmetic proofs. Check that
equivalent helper and inline source produce the same witnessed
constraints, with kernel-checked bytecode where feasible.
Measure hot arithmetic and a complete user-facing billing or
weight assignment boundary. Include full-width, unrecognized
helper, duplicate consumers and rejected forms. Check adverse
memory, static size and earlier arithmetic, language and core
controls with release A B B A measurements. Do not alter
the judge, gas table, corelib or previous fixtures.

## Changes

The candidate, 1e933725025334772269118f695d0718a5bc0046,
recognizes the exact core implementations of wide multiplication,
wide division, integer widening and the fallible result cast. The
two private inputs of division must come from single-use definitions
in its block. A unique success edge must immediately unpack and
narrow the quotient. The pass retains all intervening statements
in order. It declines shared products or quotients, wider literal
denominators and unknown rates. A repeated SSA operand is valid.
Every candidate runs through the existing lowering validator.

A typed runtime rate uses the same denominator split at 2^64 as
the weighted round. A small literal can use one division if the
quotient fits, otherwise two with an early high-digit check.
The implementation uses existing target operations and no name
or literal whitelist of callers.

## Release observations

Both releases ran on Apple M4 Max. Each suite used A B B A,
with A/A controls and repeated A/B trials on the focused cases
and the billing contract. The VM counters are deterministic.
The tables report a local execution and runner gas estimate.
They exclude compilation time, network fees and proving time.

The billing case uses a new local contract fixture.
Its public methods credit, settle and query a u256 balance using
Starknet library dispatch. Settlement prorates each line by a
u32 count and a runtime u128 total, then applies a u16 discount
in basis points. Each whole test includes array construction,
serialization, deserialization, three library calls, six storage
reads, four writes and assertions on the return and final balance.
An independent Python calculation checks the expected Cairo values.
The inputs and calls stayed the same.

| Invoice | Steps | Range checks | Gas | Holes |
|---|---:|---:|---:|---:|
| Empty | 485 → 485 | 22 → 22 | 383,310 → 383,310 | 73 → 73 |
| Single line | 763 → 654 | 82 → 49 | 415,610 → 402,100 | 73 → 73 |
| 64 lines | 18,088 → 11,112 | 3,862 → 1,750 | 2,431,610 → 1,566,970 | 73 → 73 |
| 256 lines | 70,888 → 42,984 | 15,382 → 6,934 | 8,575,610 → 5,117,050 | 73 → 73 |
| 64 large denominators | 18,088 → 10,600 | 3,862 → 1,558 | 2,431,610 → 1,506,810 | 73 → 521 |
| 64 high limb amounts | 18,151 → 11,175 | 3,862 → 1,750 | 2,437,910 → 1,573,270 | 73 → 73 |

The 256-line case used 39.4% fewer steps, 54.9% fewer checks
and 40.3% less estimated gas. The class retained its ABI, selectors
and version compatibility. The compiled hash changed. Sierra length
increased from 698 to 749 and CASM shrank from 1,559 to 1,427 words.

138 of 145 focused examples reduced steps, range checks and gas.
Nine reduced holes and 101 increased them. The seven controls
for wide results, high denominators, unbounded factors, earlier
failure, division by literal zero and ceiling subtraction were
unchanged. Tests exercise different panics at consecutive calls,
caller state before, between and after arithmetic operations,
repeated inputs and checked results at overflow boundaries.

The 146 earlier language examples, 172 commission cases, 78 wide
expression cases, 109 weighted quotient cases, 162 limb product
cases and 738 active core tests retained exact VM counters.
The seven earlier classes retained their ABI, Sierra and CASM
lengths, selectors, compatibility status and compiled hashes.

## Assurance boundary

* Context.lean lifts the arithmetic relation to arbitrary caller
  state, earlier failure, zero-denominator failure and success
  continuations. A wide product always fits, including before
  a failing intervening effect. This model assumes the verified
  core operation identities and the graph conditions above.
* In all seven standalone dynamic cases, the entire resulting
  program, including every serialized CASM word, hint string and
  hint address, equals the weighted round's independently
  checked body after entry relocation from PC 151 to PC 0.
  Review reruns its Lean checks and mutations.
* The shipped fixture class is independently compiled twice and
  matched against the release class hash. All five bounded
  division sites lie in the call graph of settle. The reusable
  divisioncheck kernels certify three runtime and two fixed
  divisions with the actual register operands, range checks,
  bounds, hint slots and words. They include arbitrary division
  witnesses. The host rejects 1,764 dynamic window mutations
  and Lean rejects 11 negative examples.

This checks the arithmetic, selected translation and representative
executions. It does not prove the Rust matcher, whole-class behavior
for arbitrary transactions or the VM.

## Reproduction

Run `python3 review.py` here for the retained receipts, fresh Lean
and mutation checks. For fresh captures, use the clean revisions
above in workspace/weighted and workspace/linerates respectively.
Build each tree with the following environment and command.

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

Use a scratch copy with fresh destinations. The A drivers and
their recorded link graph are the same ones as the weighted round.

```sh
python3 ../commission/link_tools.py control_links.json weighted words classes
python3 ../commission/link_tools.py links.json linerates words classes
python3 fixtures.py control.json --baseline weighted --candidate weighted
compare_inline_release() { python3 "$@" --baseline weighted --candidate linerates; }
compare_inline_release fixtures.py one.json
compare_inline_release fixtures.py two.json
compare_inline_release ../../language/examples.py language.json --application
compare_inline_release ../../language/examples.py repeat.json --application
compare_inline_release ../../global/compile.py classes.json
compare_inline_release ../commission/fixtures.py commission.json
compare_inline_release ../wordprices/fixtures.py wordprices.json
compare_inline_release ../weighted/fixtures.py weighted.json
compare_inline_release ../limbprices/fixtures.py limbs.json
compare_inline_release ../../flow/core.py core.json
python3 contract.py billing.json
python3 assembled.py --run assembled.json
python3 sites.py --export billing.json.gz
python3 sites.py --prove sites.json
python3 review.py
```

Compiler checks passed with `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(126 tests).
