# Measured arithmetic inside the pinned staking project

## Plan before measurement

Use the actual utility functions shipped in Starknet staking 1.14.5
pinned by the unmodified Cairo benchmark. Invoke
`compute_commission_amount_rounded_down` (used by the contract's
commission split), `compute_commission_amount_rounded_up`
(also exercised by the staking project's own test utilities)
and a full-width reward control. Keep all input files and compiler
flags identical. Measure the project's compiled size and local
function steps, range checks, holes, gas and exact successes and
failures over small, large and out-of-policy rates. These internal
function executions are distinct from external contract fees.

First inspect the lowering on a34e53e08846f0c69c2657983905ac0af464baf0
(frontier). The distinct checked-expression work in ../wordprices
may become the final control once independently qualified. Require
the same execution counters in untouched code.

A u128 amount and a u16 commission make an exact 144-bit product.
The calling convention widens the rate to u128 and invokes an
ordinary generic wide-multiplication helper before u256 division.
Try replacing this general path with an exact field product or
typed arithmetic and a cheaper verified constant division. Never
assume the commission is at most the denominator. The quotient
can exceed a u128 and that failure is observable. Preserve the
order and exact payload of every partial calculation. Retain the
unmodified full-width path for other users of a shared helper.
Check ABI, unchanged project pins and induced code growth. Include
independent proofs, adverse cases and interleaved release counters.
No edits to the pinned libraries, tariffs, judge or VM.

## External entry point plan

Also invoke the original compiled
`RewardSupplier::__wrapper__RewardSupplierImpl__calculate_current_epoch_rewards`.
Its internal BTC allocation uses the same general arithmetic with a fixed
25/100 scale. Execute on a fresh local Starknet runner state preloaded
with two deterministic dependency reads (epoch duration and yearly mint).
Use a separate fixture crate for these surrounding calls. No external
provider, account validation, real deployment or block fees. Exclude
fixture initialization from entry counters, but include calls, reads and
return decoding by the original wrapper. Check residues, zero, max,
exact arithmetic, first failing division and identical syscall counts.

## Compiler and qualification

Use isolated commit `562c46a3c103077859b805a43e0dff6672f5030c`,
tree `a01a91edc28ecddd7aeb9bee6363af9092663daa`. Applying its
patch with `git am` on the clean control reproduced the tree.
Neither compiler contains the separate price expression change.

The pass accepts a particular *body*, regardless of user names.
It checks the exact monomorphized wide product, divisor extension,
division and final narrowing, including the installed corelib
arithmetic implementations inside the generic division trait.
The ceiling helper is checked separately. Extra guards, other
arithmetic and alternate conversions disable the substitution.
The amount is an ordinary u128. The other factor must have an
actual widening from u8/u16/u32/u64 or be a suitable constant.
The divisor must be constant, at least two and strictly below
2^58. The caller's surrounding work, effects, argument evaluation,
failure continuation after the narrowing and other calls to
the original helper remain in place. A failed eligibility,
target capability, typing or CFG validation check retains the
original program.

For K = 2^64, R = 2^128, divisor D and corrected product P,
the proof establishes P < R K even for ceiling division. Use
one bounded integer quotient if the maximum result fits u128.
Otherwise divide P by D K, giving h and r. The complete
quotient equals h K + floor(r/D), with the low quotient less
than K. A failed h-to-u64 downcast therefore means precisely
the original `None`. Only the successful arm needs the second
division. Both denominators fit Sierra's existing small-divisor
template. No new VM operation, builtin or gas tariff is needed.

The release builds ran on an Apple M4 Max, 14 logical cores,
macOS 15.3.1, Rust 1.97.1, one runner thread. The measurements
are deterministic local exercise costs. Wall time, proof time
and paid network fees were not measured.

## Unchanged staking sources

The upstream project's own benchmark pins Starknet staking
`6467407bb81862b30ad44d6028351032a5c369b8`, the OpenZeppelin
dependency `f1c15a30a44311166e0368081c5f79ab5a02c1d3` and Starkware
utilities `c19a9487eb7377a147a63189bc8dd4c126b61522`. The measurement
driver validates these worktrees and links against the exact
cairo-test release libraries by following Cargo's fingerprints.
It uses the benchmark database to compile the full original
staking crate, then invokes the installed functions by their
compiled identifiers with explicit arguments.

The two independent A B B A captures executed 31 cases per sample,
29 distinct across the three functions. Two expressions for
the first non-fitting position at rate 65,535 coincide. The suite
keeps both requests. Successes matched independent unbounded
integer calculations. Overflows preserved every element of
the panic packets. Unchanged high-width rewards use the shared
generic helper. The production commission split uses round-down.
Round-up is also called from the project's own test utilities.

| Local utility invocation | Steps A → B | Gas estimate A → B | Range checks A → B | Holes A → B |
|---|---:|---:|---:|---:|
| Commission down, success | 96 → 23 | 12,380 → 2,880 | 24 → 7 | 7 → 2 |
| Commission down, overflow | 106 → 27 | 12,380 → 2,880 | 24 → 4 | 1 → 1 |
| Commission up, success | 108–112 → 24 | 14,120 → 2,980 | 26 → 7 | 7–9 → 2 |
| Commission up, overflow | 118 → 28 | 14,120 → 2,980 | 26 → 4 | 3 → 1 |
| Full-width rewards, success | 96 → 96 | 12,380 → 12,380 | 24 → 24 | 7 → 7 |
| Full-width rewards, overflow | 107 → 107 | 12,380 → 12,380 | 24 → 24 | 1 → 1 |

Full project Sierra statements fell from 84,392 to 84,237 and
function count from 535 to 533. Static size is mixed. The isolated
down wrapper including both tails increased from 52 to 64 signed
words as the caller absorbed work from a shared function. Up
fell from 87 to 66. Full-width rewards stayed at 51. Both
deployed-class comparisons preserved the ABI and selectors,
passed version compatibility and changed the compiled hash.

| Unmodified contract | Sierra felts A → B | CASM words A → B |
|---|---:|---:|
| Staking | 33,214 → 33,232 | 71,189 → 71,188 |
| RewardSupplier | 7,494 → 7,449 | 18,097 → 17,903 |

## Generality and limits

The separate, generated 172-case suite ran under A/A and two
independent A B B A comparisons. It varies both rounding modes,
four factor widths, five divisor classes and boundaries including
overflow, side effects, malformed helpers and earlier failures.
134 cases lowered gas, 133 lowered steps and 133 lowered range
checks. None increased these counters. One earlier failure
retained 27 steps while the estimated charge decreased. This
distinguishes estimator savings from executed work.

Memory holes fell in 27 cases and increased in 72, with up to
25 additional holes over a test containing five calls. Combined
suite holes increased from 774 to 1,353 even as total steps
decreased from 74,949 to 30,406. Every case adding holes also
saved a larger number of steps. These totals depend on the
deliberate workload mix. The unchanged real-project measurements
above are more informative about actual use. Four originally
unused Option return values produced must-use diagnostics on
the control. The fixture now discards them explicitly. No
compiler or input arithmetic changed to handle this.

## Scope of the proofs

`Ratio.lean` proves source intermediate checks including both
steps of ceiling adjustment, one- and two-stage division,
exact quotient reconstruction and the narrowing equivalence
for all admitted input triples. Its division proof checks both
directions with arbitrary witnesses. `Encode.lean` additionally
uses the concrete shifted remainder range check and field
equations. It reconstructs every signed instruction word on the
two commission paths including jumps, both return layouts and
the overflow message. `translation.py` compares the generated
templates to all actual words, hint texts and offsets and checks
the assembled packet against the observed panic values.
Lean 4.36.0 accepted both template comparisons and rejected
146 mutations, covering each word and each hint position and text.

These are kernel proofs of the mathematical relations, the
independently lifted constraint model and the template equalities.
Trust remains in the source-to-model association, reviewed CASM
instruction semantics, corelib operations, Rust matcher,
rewiring and the runner. The one-division path has a general
arithmetic proof and independent execution tests. The complete
bytecode template check applies only to the two commission
wrappers, both of which need the two-division path.

## Entire production wrapper, simulated dependencies

A separate experiment invokes the unchanged
`RewardSupplier::__wrapper__RewardSupplierImpl__calculate_current_epoch_rewards`.
The production function reads its dependency addresses, calls the
two contracts, derives epochs per year, divides the mint, computes
the 25/100 BTC share and returns the STRK and BTC amounts. Its
original Cairo implementation and both contract dependencies from
the pinned checkout remain untouched. The local runner directs
those reads to a separate fixture providing only the yearly mint
and serialized epoch data. This isolates the caller without
recreating a specific live deployment.

For every input, a separate setup function deploys the fixture
and initializes the two address slots in the local state. No
setup resources enter the wrapper totals. The measured call
uses the original ABI wrapper with empty calldata. Both arms
retain two CallContract, four StorageRead and one GetExecutionInfo.
We compare the complete response span or panic payload with
independent expected values. Nine successes and two earlier
divide-by-zero failures agreed in each of two A B B A captures.

| Wrapper case | Steps A → B | Gas estimate A → B | Range checks A → B | Holes A → B |
|---|---:|---:|---:|---:|
| 10^25 yearly mint, one-hour epochs | 360 → 277 | 233,730 → 223,760 | 58 → 37 | 43 → 43 |
| Maximum u128 mint, annual epoch | 360 → 277 | 233,730 → 223,760 | 58 → 37 | 43 → 43 |
| Zero mint, one-hour epochs | 359 → 276 | 233,730 → 223,760 | 58 → 37 | 43 → 43 |
| Zero epoch duration | 253 → 253 | 234,640 → 224,670 | 26 → 26 | 115 → 55 |
| Duration longer than one year | 262 → 262 | 234,640 → 224,670 | 29 → 29 | 109 → 49 |

The 23.1% step saving on a normal success becomes a 4.3% gas
saving at this boundary, which includes both dependency calls.
On earlier failures the estimated charge decreases because
branch costs are balanced, even though the executed steps do
not change. The unrelated suite of 146 application tests ran
twice in A B B A order. It had no counter changes. A separate
corelib A B B A kept all 738 costs identical with the same three
ignored print tests. All seven other contract controls retained
their sizes, ABI, selectors, compatibility and compiled hashes.

## Reproduction

Use the named clean trees under `workspace` with
`RAYON_NUM_THREADS=1`. Build
`cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
The candidate passed `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(121 tests). From this directory, `python3 review.py` verifies
retained artifacts, counters, source identities and the Lean
claims. To measure afresh use separate filenames and the pinned
project in `workspace/flow-staking` from
`../../flow/staking_setup.py`. If `frontier-classes` is missing,
use `link_tools.py` to create the classes client for frontier too.
The capture commands below assume fresh output paths. The
pre-existing app source emits two unused-import warnings in the
external wrapper harness, which retains the benchmark's permission
for warnings.

```sh
python3 link_tools.py links.json commission words classes
python3 stake.py --run stake.json
python3 entry.py --run entry.json
python3 translation.py proof.json
python3 fixtures.py control.json --baseline frontier --candidate frontier
for file in one two
do
    python3 fixtures.py "$file.json" --baseline frontier --candidate commission
done
for file in language repeat
do
    python3 ../../language/examples.py "$file.json" --baseline frontier --candidate commission --application
done
python3 ../../global/compile.py classes.json --baseline frontier --candidate commission
python3 ../../flow/core.py core.json --baseline frontier --candidate commission
python3 review.py
```
