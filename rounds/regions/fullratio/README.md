# Two-word quotient without wide verification tokens

## Plan before implementation

Use the isolated inline ratio round as the control once qualified,
otherwise use 900df2e9a and bring over the needed inline matcher.
Do not change the installed Sierra, VM, corelib, gas schedule, judge
or prior test inputs. Study the ordinary full-width x*y/d shape with
all three arguments runtime u128 and a checked conversion to u128.

Let K = 2^64 and R = K^2. First write x = xh*K + xl. Split the exact
product xl*y into c*K + b. Then a = xh*y + c is below K*R, and
x*y = a*K+b. Neither operand of a field instruction approaches the
modulus. For nonzero d, write a = q*d + r. The final floor quotient
is q*K + floor((r*K+b)/d).

* For d at least K, both divisions have at most 192-bit numerators
  and output quotients below R. The backend can check the smaller
  of the divisor and quotient using the square-root upper bound.
* For d below K, a at least R proves a narrowing failure. Otherwise
  both divisions have numerators below R. Existing small-divisor
  constraints suffice.
* Preserve division by zero before attempting either decomposition.
  Check the final result even if either high digit is live. Track
  the conservative 193-bit endpoint for the final reassembly.

Prefer a single optimized implementation of the generic helper and
retain earlier narrower call-site plans. Exercise true full-width
inputs on both sides of each boundary, explicit failures, correlated
operands and arbitrary low-bit models. Check arbitrary hints and
machine-check the decomposition, all bounds, overflow, and exact
checked result. Reuse existing assembly checks. Compare release
A/B twice and measure entire changed application paths including
ordinary pinned staking reward logic where feasible. Keep static
size, gas, memory holes, generated class identity, neutral controls
and adverse deltas visible.

## Results

Compared 1e933725025334772269118f695d0718a5bc0046 with
7c54ebf09b3c9d7eb2904a89a8e26654cc7c691e on Apple M4 Max.
The focused workload repeated two release A B B A comparisons
after an A/A control. These are deterministic runner counters
and gas estimates. No network fees or proving times were measured.

Use the compiler change with the narrow operand follow-up. This
standalone revision regresses one weighted control when both
arguments come from widened u64 values.

### Pinned staking project

The unmodified `compute_rewards_rounded_down` utility used
2,720 less gas in all 75 inputs, including exact panic payloads.
All 28 commission controls in that harness stayed identical.
The project ran A B B A without any setup helpers in its classes.

| Direct reward calculation | Steps | Range checks | Gas | Holes |
|---|---:|---:|---:|---:|
| 1,024 × 5,000 / 8,192 | 96 → 61 | 24 → 15 | 12,380 → 9,660 | 7 → 15 |
| All three at u128 maximum | 96 → 65 | 24 → 16 | 12,380 → 9,660 | 7 → 12 |
| Same operands divided by 1, overflow | 107 → 60 | 24 → 10 | 12,380 → 9,660 | 1 → 19 |
| Zero operands and divisor | 55 → 28 | 9 → 0 | 12,380 → 9,660 | 35 → 36 |

The unmodified `Pool.get_pool_member_info_v1` entry ran on
an isolated checkpoint ledger. Preparation, including deploying
the oracle, runs before measurement. The oracle returns the
current epoch and a commission of 173 with an empty pool list.
This fixture represents a local storage image and may include
boundary states unreachable through public deposits. The entry
executes the original storage reads, contract calls, loop, reward
calculation, checked accumulator and result serialization. For
N successive balance changes, compare against the sum of N+1
individually floored rewards, including the initial checkpoint.
Two A B B A comparisons agreed across 17 inputs, including a
zero denominator, a reward overflow and an accumulator overflow.

| Balance changes and divisor | Steps | Range checks | Gas | Holes |
|---|---:|---:|---:|---:|
| 7 with 2^64−1 | 7,298 → 7,018 | 821 → 749 | 3,477,310 → 3,455,550 | 542 → 606 |
| 7 with 2^64 | 7,298 → 7,050 | 821 → 757 | 3,477,310 → 3,455,550 | 542 → 582 |
| 64 with 10^16 | 49,763 → 47,488 | 6,065 → 5,480 | 22,406,440 → 22,229,640 | 3,107 → 3,627 |
| 256 with 10^27 | 192,803 → 184,836 | 23,729 → 21,673 | 86,167,720 → 85,468,680 | 11,747 → 13,032 |

In the 256-change case this saved 4.13% of steps, 8.66%
of range checks and 0.81% of gas. Storage reads (3,633),
external calls (2) and Pedersen instances (2,578) stayed
identical. The arithmetic improvement has a smaller impact at
the storage boundary. Holes increased in all 17 cases.

The deployed Pool class grew from 16,738 to 16,825 Sierra
words and 39,155 to 39,218 CASM words. Staking grew from
33,294 to 33,369 and 71,316 to 71,379 respectively.
Both hashes changed, with identical ABI, selectors and
compatibility status. MintingCurve and RewardSupplier retained
their class hashes and sizes.

### Controls

112 of 120 focused tests improved steps, range checks and gas.
One reduced holes and 90 increased them. No case increased the
sum of steps and holes. The 146 earlier application tests,
78 word expressions, 162 limb cases and 738 active core tests
kept exact counters. All seven prior classes were unchanged.
18 of 172 commission cases and one of 145 inline cases reduced
steps and gas. Of 109 weighted tests, one improved steps and
two improved gas. One test regressed.

In that test, `remain_small`, a general u128 helper receives
two widened u64 values. Optimizing the generic body ahead of
inlining lost the narrower post-inline division. Steps went
from 39 to 70, checks from 4 to 15, gas from 4,180 to 9,560
and holes from 1 to 9. The fixed-point follow-up must restore
the narrow product path before adoption.

## Assurance

Digits.lean proves both directions of the checked relation,
including arbitrary division witnesses, no field wrap,
preliminary overflow, terminal range checks, zero and caller
continuations. Exhaustive enumeration matched all 16,777,216
triples of the reduced eight-bit model. Full-width tests add
509 integer reference triples and three division-by-zero cases.

A separate exporter compiled Pool twice and matched its hash
and length with the normal project. Six bounded divisions in
function 180 are reachable from the recorded external entry.
The checker matches their Sierra types and stack arguments
to the digit model and verifies all eight bounded division
windows in the class with Lean. It rejects 3,258 host mutations
and 12 kernel negatives. This binds arithmetic to actual division
instructions. The Rust recognizer, remaining instructions and
complete stateful execution are outside this proof.

## Reproduction

Use `python3 review.py` for retained evidence and fresh proof
checks. For new captures use clean workspace/linerates and
workspace/fullratio at the releases above. Build each via

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

Use fresh destinations in a scratch checkout of this directory,
with the pinned staking checkout. The A link graph and drivers
were reused from the inline ratios round.

```sh
python3 ../../flow/staking_setup.py
python3 ../commission/link_tools.py control_links.json linerates words classes
python3 ../commission/link_tools.py links.json fullratio words classes
python3 fixtures.py control.json --baseline linerates --candidate linerates
compare_digits_release() { python3 "$@" --baseline linerates --candidate fullratio; }
compare_digits_release fixtures.py one.json
compare_digits_release fixtures.py two.json
compare_digits_release ../../language/examples.py language.json --application
compare_digits_release ../../language/examples.py repeat.json --application
compare_digits_release ../../global/compile.py classes.json
compare_digits_release ../commission/fixtures.py commission.json
compare_digits_release ../wordprices/fixtures.py wordprices.json
compare_digits_release ../weighted/fixtures.py weighted.json
compare_digits_release ../limbprices/fixtures.py limbs.json
compare_digits_release ../linerates/fixtures.py inline.json
compare_digits_release ../../flow/core.py core.json
python3 pool.py --run pool.json
python3 project_check.py --run project.json
python3 sites.py --export pool.json.gz
python3 sites.py --prove sites.json
python3 models.py models.json
python3 review.py
```

Compiler format and Clippy checks passed alongside
`cargo test --release --locked --lib -p cairo-lang-lowering`
(126 tests).
