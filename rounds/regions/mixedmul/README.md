# Mixed-radix full multiplication

## Plan before implementation

Control pricescales at 327cadb77. Optimize the full u256 wide
product to u512 behind the existing corelib identity. Test
unchanged OpenZeppelin u256_mul_div on small and high inputs,
including quotient overflow, division by zero and all rounding
behaviors. Verify all four limbs independently on carries, cross
terms, shared inputs and the maximum product. Check controls
where a product is reused, narrowed or wrapping, and report
adverse size, gas or resource changes. No change to corelib,
Sierra, VM, gas schedule, judge or prior fixtures.

Let K = 2^64 and R = K². Split both words of one factor into
digits in base K. Keep the other factor in base R. Each column
is low + K·high + carry in unbounded integers. In the outer
columns low and high are each one K by R product, and in the
middle they are sums of two products. First divide high by
K in the outer columns and 2K in the middle. Call the resulting
quotient q and remainder t. Then divide low + K·t + carry by
R to recover one output word and another quotient c. Pass
q+c or 2q+c to the next column. The final carry is below R
since a product of two 256-bit unsigned integers fits 512 bits.

Use existing typed bounded integer constraints. Check every
intermediate endpoint below the field modulus and each quotient
below R. Account for a middle carry that can exceed R. Prove
the arithmetic identity and witness bounds independently and
inspect actual emitted division windows. Expect fewer checks
by sharing the two input splits and eliding per-product packing.
Compare paired release A B B A counters and size before accepting,
with emphasis on unchanged ordinary application call paths.

## Release results

Control pricescales 327cadb770d22cb9f88a34c65572b0ee7f9e5833.
Candidate mixedmul dd20f46a1f74c836c7eb80f96b1d883cb9836b2b.
Interleaved A B B A release comparisons on Apple M4 Max, macOS
15.3.1, using one worker per run. The focused, original upstream
and vault suites include an A A A A control and two identical
A B B A trials. These are local Cairo test runner counters under
concurrent host load. They do not measure time, fees or proving.

### Unchanged OpenZeppelin code

The compiler benchmark pins [OpenZeppelin 2.0.0](https://github.com/OpenZeppelin/cairo-contracts/tree/f1c15a30a44311166e0368081c5f79ab5a02c1d3/packages/utils/src).
The original math.cairo and tests/test_math.cairo files are loaded
byte for byte into a temporary project. oz.py checks both digests,
exercises all six tests enabled without the fuzzing feature and
requires the exact three unused-import warnings. This includes
the rounding logic, checked u512 quotient conversion and remainder
of the original u256_mul_div.

| Upstream test | Steps | Gas | Range checks | Holes |
| --- | ---: | ---: | ---: | ---: |
| Round down, small | 1,844 → 1,612 | 229,354 → 202,034 | 421 → 365 | 116 → 96 |
| Round down, large | 4,363 → 3,783 | 551,590 → 483,290 | 1,043 → 903 | 280 → 242 |
| Result exceeds u256 | 367 → 309 | 50,336 → 43,506 | 99 → 85 | 38 → 33 |
| Division by zero | 13 → 13 | 1,200 → 1,200 | 0 → 0 | 1 → 1 |

The two round-up tests matched the corresponding round-down
counters. A separate 52-case suite includes zero divisors, exact
MAX²/MAX, quotients exceeding u256, rounding a maximum quotient
up by one and both pairs of rounding modes. For example,
(2^256−2)²/(2^256−3) has the maximum quotient and remainder one.
Rounding up still reports u256_add Overflow.

### Application dispatch

The vault is a new Starknet fixture using the unchanged math.cairo
module. It dispatches a deposit, a share allocation over a span
and a balance query. Every trial checks both returned and stored
balances against independent Python integers. Each retains three
library calls, six reads and four writes. The empty batch is
unchanged. All seven nonempty cases improve on all four metrics.

| Positions | Steps | Gas | Range checks | Holes |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1,068 → 1,010 | 453,696 → 446,866 | 138 → 124 | 107 → 102 |
| 64 ordinary | 32,505 → 28,793 | 4,341,174 → 3,904,054 | 7,194 → 6,298 | 1,934 → 1,614 |
| 64 high limbs | 32,374 → 28,662 | 4,340,874 → 3,903,754 | 7,194 → 6,298 | 2,062 → 1,742 |
| 256 | 128,313 → 113,465 | 16,188,726 → 14,440,246 | 28,698 → 25,114 | 7,527 → 6,247 |
| 1 maximum | 1,065 → 1,007 | 453,696 → 446,866 | 138 → 124 | 108 → 105 |

The class retained its ABI and all selectors. CASM fell from
2,215 to 2,072 words, while Sierra increased from 895 to 944.
The compiled hash changed. The 256-position workload reduced
steps by 11.6%, gas by 10.8%, checks by 12.5% and holes by 17.0%.

### Arithmetic and assurance

* All 96 applicable cases in the focused suite improve steps,
  gas, range checks and holes. Seven are unchanged, including
  a same-name user function, a different width, wrapping arithmetic
  and all four zero-denominator modes. In 16-product groups,
  range checks fall from 672 to 448, a saving of 14 per product.
  The extra static Sierra size of the vault is an adverse result.
* The compiler matches the entire ordered single-block graph,
  including four core wide products, five exact carry additions,
  the two bounded carry accumulations, the final wrapping addition
  and limb order. It rejects changed arguments or any additional
  statement. The existing optimizer target must support the
  bounded arithmetic, upcasts and constant representation. Rust
  regressions perturb the original lowered core function by
  deletion, duplication and argument or result swaps.
* Mixed.lean checks all three columns and the final wrapped carry
  for arbitrary inputs, including arbitrary division witnesses.
  The largest typed dividend needs 194 bits. The final independent
  carry bound reaches R, so retaining the wrapping operation avoids
  an invalid upcast. The correlated product identity proves the
  actual carry is smaller. models.py exhausts all 65,536 products
  of two 8-bit inputs in a reduced model and tests 496 full-width
  pairs, including 14 with a middle carry exceeding one word.
* The independent Vault class compilation matches the release
  hash. All eight division signatures agree with the proven bounds.
  The divisioncheck kernels replay five fixed-divisor and three
  register-divisor windows, including the singleton denominator R,
  at their actual PCs and register locations. All eight are in
  function 20 reachable from allocate. The host rejects 2,148
  mutations, and Lean rejects six negative examples.
* The arithmetic proof assumes the stated source operation
  semantics. The translation checks cover these division windows.
  No claim is made for the Rust matcher, the complete VM, the
  entire class, the original u512 division or deployed behavior.

### Existing workloads

The 738 active corelib tests include 12 lower step and range-check
counts, 14 lower gas and hole counts and no increases. The existing
u256_div_mod_n test moves from 4,232 to 3,826 steps and 1,335 to
1,237 range checks. Both secp256k1 and secp256r1 verify_signature
tests move from 1,067 to 951 steps and 296 to 268 checks. Their
hole counts move from 34 and 35 respectively to
27 holes. The gas improvement is small relative to syscall costs.
The literal u256_wide_mul test folds to four steps. It is excluded
from the runtime examples above. The 146 language cases, seven
compiled classes and earlier commission, wordprices, weighted,
limbprices, linerates, fullratio and pricescales suites are unchanged.

## Reproduce

Use the local OpenZeppelin checkout pinned by the upstream
staking benchmark under workspace/flow-staking/openzeppelin.
If needed, provision it first via `python3 ../../flow/staking_setup.py`.
Run `python3 review.py` for retained receipts, fresh Lean proofs,
kernel checks and mutations. To capture again, use clean trees
at the pins above in workspace/pricescales and workspace/mixedmul.
For both trees build the release tools with

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

In a scratch copy of the round with fresh destinations, using
the same sidecars as pricescales for the control, run

```sh
python3 ../commission/link_tools.py control_links.json pricescales words classes
python3 ../commission/link_tools.py links.json mixedmul words classes
python3 fixtures.py control.json --baseline pricescales --candidate pricescales
compare_mixed_product() { python3 "$@" --baseline pricescales --candidate mixedmul; }
compare_mixed_product fixtures.py one.json
compare_mixed_product fixtures.py two.json
compare_mixed_product ../../language/examples.py language.json --application
compare_mixed_product ../../language/examples.py repeat.json --application
compare_mixed_product ../../global/compile.py classes.json
compare_mixed_product ../commission/fixtures.py commission.json
compare_mixed_product ../wordprices/fixtures.py wordprices.json
compare_mixed_product ../weighted/fixtures.py weighted.json
compare_mixed_product ../limbprices/fixtures.py limbs.json
compare_mixed_product ../linerates/fixtures.py inline.json
compare_mixed_product ../fullratio/fixtures.py full.json
compare_mixed_product ../pricescales/fixtures.py scales.json
compare_mixed_product ../../flow/core.py core.json
python3 contract.py vault.json
python3 oz.py upstream.json
python3 sites.py --export vault.json.gz
python3 sites.py --prove sites.json
python3 models.py models.json
python3 review.py
```

The compiler passed `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(127 tests).
