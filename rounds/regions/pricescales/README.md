# Fixed-point quotient planning

## Plan before implementation

Use the fullratio candidate after its gates, or retain 1e9337250
and the independently checked digit proof if the runtime variant
does not meet its execution objectives. Extend automatic arithmetic
planning to decimal and binary scales known during lowering.
Typical examples are 10^18, 10^27 and 2^64. The recognized
operation remains a private u128 wide product, checked quotient
and fallible result cast. The selector must work for any admitted
literal, with no application or scale whitelist.

* A typed narrow factor bounds the product below 2^192. Select
  one exact division when the quotient fits. Otherwise choose a
  two-digit split with an exact high-limb check. A small divisor
  may have a large scaled counterpart when multiplied by 2^64.
* For a full product, first form two exact digits a and b as in
  fullratio. Select the existing small or large path statically.
  Retain every narrowing failure. Preserve direct inline and pure
  helper callers. Reject the ambiguous ceiling case for full factors.
* Admit a constant denominator D from 2 to 2^128−1, provided the
  numerator is bounded by 192 bits and the quotient by 128. When D
  is below 2^122 the existing constant-divisor witness suffices.
  Otherwise the quotient is below 2^70 and the installed bounded
  division can check it using the small-quotient schedule.
* Keep the installed Sierra, VM, gas schedule, corelib and judge
  unchanged. Check arbitrary-witness soundness and completeness,
  instantiate the deployed division windows, and test both ends
  of the output range. Include all admission boundaries and
  overflowing, aliased, rejected and unchanged operations.

Evaluate paired release A B B A comparisons on ordinary invoice
or portfolio calculations, not only arithmetic kernels. Record
class sizes, changed hashes, ABI compatibility, runner steps,
gas, range checks and holes, including all adverse changes.
Retest earlier arithmetic fixtures, applications and corelib.

## Release comparison

Control fullratio 7c54ebf09b3c9d7eb2904a89a8e26654cc7c691e.
Candidate pricescales 327cadb770d22cb9f88a34c65572b0ee7f9e5833.
On Apple M4 Max, macOS 15.3.1, release, interleaved A B B A.
The focused and dispatch suites include a control A A A A and
two identical release A B B A comparisons. These are Cairo runner
counters under concurrent host load. They do not measure fees,
prover time, deployed transactions or elapsed compile time.

Portfolio is a new application fixture. Every test dispatches a
deposit, a book call over a span of positions and a balance read
using the local Starknet library dispatcher. Each position uses a
quantity and price, a 10^18 scale, a 10^27 index and a 10^18
haircut. Python integers independently determine the final u256
balance. Each case retains 3 library calls, 6 reads and 4 writes.

| Positions | Steps | Gas | Range checks | Holes |
| --- | ---: | ---: | ---: | ---: |
| 0 | 487 → 487 | 383,510 → 383,510 | 22 → 22 | 73 → 73 |
| 1 | 839 → 704 | 424,890 → 408,520 | 106 → 69 | 73 → 75 |
| 64 regular | 23,015 → 14,375 | 3,031,830 → 1,984,150 | 5,398 → 3,030 | 73 → 201 |
| 64 high limbs | 23,203 → 14,469 | 3,050,630 → 1,992,610 | 5,398 → 3,030 | 73 → 107 |
| 256 | 90,599 → 56,039 | 10,976,790 → 6,786,070 | 21,526 → 12,054 | 73 → 585 |

The 64-position tiny and full-reserve cases had the same counters
as regular. The compiled class changed hash and shrank from 1,675
to 1,512 CASM words. Sierra size increased from 690 to 785. ABI
and all three external selectors stayed identical. The 256-position
case reduced steps by 38.1%, gas by 38.2% and range checks by
44.0%, at a cost of two more holes per position.

### Boundaries and regressions

The 200 tests cover 768 precision and endpoint comparisons plus
eight control and composition tests. Steps decreased in 169 tests,
gas in 177 and range checks in 150. None of those metrics increased.
Holes decreased in 43 and increased in 60, at worst from 1 to 53
for four full products with divisor 2. The 23 unchanged tests
include a shared product, a high denominator word, dynamic division,
division by zero, a full-width ceiling and the earlier short scales.
The first and later failed casts still raise their distinct panics.

The prior fullratio round caused a regression for a runtime
denominator and two inputs that were both widened. The replacement
recovers both typed values, determines the exact product bound and
uses a single division. For all 16 input-width pairs in
{8,16,32,64}², test denominators are zero, one, five, 2^64 and
2^128−1. Every one of the 80 cases regressed in steps and gas from
linerates (1e9337250) to fullratio. Every case now improves over
both releases. Against linerates the reduction is 6–7 steps and
600–690 gas, unchanged range checks and one extra hole in 60 cases.
The independent weighted remain_small test changed from 39 to 70 to
33 steps, 4 to 15 to 4 checks and 4,180 to 9,560 to 3,580 gas.

The existing commission suite improved in steps and range checks
on 32/172 tests and gas on 33/172, with 25 lower and four higher
hole counts. The fullratio suite improved all four metrics on
13/120 cases. The 146 language applications, 738 corelib tests,
78 wordprices, 162 limbprices, 145 linerates and seven compiled
class controls were unchanged.

### Assurance

Scale.lean checks the arithmetic and witness relation for both
division algorithms, including where the scaled divisor crosses
the short-divisor limit. A typed product below 2^192 can be
divided directly if the quotient fits. Otherwise divide by
D·2^64 and retain the checked high digit before dividing the
remainder. A full product uses the exact digits from Digits.lean,
selects the high-bound check statically and recovers the full
quotient before narrowing. At D = 2^128−1 even the conservative
quotient endpoint fits u128. The proofs also instantiate the
runtime denominator verifier for each of the 16 narrower type pairs.
The reduced model exhausts 317,440 cases across all branch outcomes.

The independently compiled class in portfolio.json.gz matches the
release class hash. Its ten bounded divisions are reachable from
book. The divisioncheck kernels validate all nine immediate windows
and one register-divisor window against emitted words, hint slots,
registers and range-check constraints with arbitrary witnesses.
The checks reject 716 host mutations and six kernel negatives.
They cover arithmetic and these translation windows. The Rust
matcher, entire class behavior, compiler and VM remain outside
these proofs.

## Reproduction

Run `python3 review.py` in this directory for retained measurements
and fresh Lean and mutation checks. New captures need clean
workspace trees named fullratio, pricescales and linerates at the
pins above. Build each with the same environment.

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

From a scratch copy of this round with fresh destination paths,
use the same fullratio drivers as the earlier release and run

```sh
python3 ../commission/link_tools.py control_links.json fullratio words classes
python3 ../commission/link_tools.py links.json pricescales words classes
python3 fixtures.py control.json --baseline fullratio --candidate fullratio
compare_price_scales() { python3 "$@" --baseline fullratio --candidate pricescales; }
compare_price_scales fixtures.py one.json
compare_price_scales fixtures.py two.json
compare_price_scales ../../language/examples.py language.json --application
compare_price_scales ../../language/examples.py repeat.json --application
compare_price_scales ../../global/compile.py classes.json
compare_price_scales ../commission/fixtures.py commission.json
compare_price_scales ../wordprices/fixtures.py wordprices.json
compare_price_scales ../weighted/fixtures.py weighted.json
compare_price_scales ../limbprices/fixtures.py limbs.json
compare_price_scales ../linerates/fixtures.py inline.json
compare_price_scales ../fullratio/fixtures.py full.json
compare_price_scales ../../flow/core.py core.json
python3 narrow_pairs.py previous.json --baseline linerates --candidate fullratio
compare_price_scales narrow_pairs.py pairs.json
python3 narrow_pairs.py direct.json --baseline linerates --candidate pricescales
python3 contract.py portfolio.json
python3 sites.py --export portfolio.json.gz
python3 sites.py --prove sites.json
python3 models.py models.json
python3 review.py
```

The compiler passed `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(126 tests).
