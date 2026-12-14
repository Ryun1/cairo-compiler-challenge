# Runtime denominators in weighted arithmetic

## Plan before implementation

Combine e6208b78a and 562c46a3c in that order, clean control
d17d6ba682ebdc48c366627e50f845f9db4aac41 (quantities).
Use the existing lowering, target operations, corelib and gas
schedule. Leave the judge, project, and pinned libraries unchanged.

The pinned staking project's `get_stakers` iterates over storage,
reads balances and calculates each staking weight using a runtime
u128 total and a fixed scale. The earlier ratio plan required a
constant denominator. Study the arithmetic domain for a full-width
runtime denominator, including zero and overflowing results. Propose
a general plan using an exact wide product, a 64-bit weight bound,
and two strategies selected by the denominator. On large denominators
one quotient fits. On small denominators, divide the original amount
first, then divide the exact residual product. The base quotient times
the weight plus that residual quotient is the original floor ratio.
Test preserving a zero denominator's exact panic and the full `Option`
narrowing behavior. Require proof of no wrapping and proof of the
quotient for arbitrary valid witnesses, with both large-denominator
algorithms considered.

Prefer measuring the complete unchanged `get_stakers` ABI wrapper
in a fresh local state. Initialize checkpoint data separately and
compare response spans including addresses, powers, omitted zero
powers and empty lists. Exclude fixture initialization but keep all
caller storage reads and builtins. Capture complete class sizes,
ABI, selectors, compatibility and static increases. Check the
previous commission and expression cases plus broad controls.
Record A/A and repeated A B B A on release CLIs, including adverse
counters and controls at incompatible shapes or scales. Use
independent integer oracles and Lean. Distinguish runtime, gas
estimates, deployment-size tradeoffs and prover costs.

## Result on the unchanged staking contract

Control d17d6ba682ebdc48c366627e50f845f9db4aac41. Candidate
900df2e9a036807b1b7c88a20866b99939d477c0, tree
e7dc7e19a2260dc98c46337cf726580705801f9e, reproduced by an
independent git am replay. Apple M4 Max, macOS 15.3.1, rustc
1.97.1. Counts are deterministic across two release A B B A
rounds using fresh runner state. These are VM resources and
runner gas estimates, without a network or proving-time claim.

With 64 simulated dual-asset stakers the unmodified
`StakingConsensusImpl::get_stakers` entry point used **9.3% fewer
steps, 25.9% fewer range checks and 2.1% less estimated gas**.
Memory holes increased by 8.7% in this case. Keeping the same
number of stakers but using only the base asset reduced holes
by 10.8% for large totals.

| Full ABI operation | Steps | Range checks | Holes | Gas |
|---|---:|---:|---:|---:|
| Empty | 696 → 696 | 60 → 60 | 214 → 214 | 312,330 → 312,330 |
| One, small total | 1,597 → 1,544 | 141 → 125 | 507 → 468 | 714,830 → 711,490 |
| Eight, large total | 7,904 → 7,416 | 708 → 556 | 2,558 → 2,302 | 3,532,330 → 3,505,610 |
| Eight, two assets | 12,633 → 11,545 | 1,254 → 950 | 2,425 → 2,617 | 5,647,220 → 5,540,260 |
| 64, small total | 58,360 → 54,968 | 5,244 → 4,220 | 18,966 → 16,470 | 26,072,330 → 25,858,570 |
| 64, large total | 58,360 → 54,456 | 5,244 → 4,028 | 18,966 → 16,918 | 26,072,330 → 25,858,570 |
| 64, two assets | 93,609 → 84,905 | 9,374 → 6,942 | 17,657 → 19,193 | 41,703,940 → 40,848,260 |
| Missing total, panic | 1,320 → 1,293 | 110 → 101 | 462 → 474 | 687,960 → 673,490 |
| Overflow, panic | 1,374 → 1,325 | 125 → 111 | 499 → 452 | 677,060 → 673,490 |

[ledger.cairo](ledger.cairo) is a separate initializer for storage
and checkpoint history. The measured entry uses epoch zero, includes
all storage reads and external ABI work, and excludes initialization.
All 16 inputs matched, including exact returned spans or panic packets,
all syscalls, and the number of Pedersen invocations. An integer oracle
independently recomputes powers, order, inactive filtering, omitted
zeros and empty results. Two intentionally inconsistent states exercise
panic continuations. These inputs are controlled scenarios rather than
observed production distributions.

[project.json](project.json) captures the unmodified project without
the initializer. The Staking class grew by 62 Sierra words
(33,232 → 33,294) and 128 CASM words (71,188 → 71,316). Its hash
changed. RewardSupplier remained identical at 7,449 Sierra and
17,903 CASM words. Both classes retain the same ABI, selectors and
libfunc compatibility. Project compilation now emits one additional
function and 22 additional statements.

## How the plan works

A full u128 amount x, typed or literal weight y below K = 2^64,
and a runtime u128 denominator d feed a recognized pure floor helper.
Require the installed conversions, product, division and narrowing,
including the divisor-zero literal used by the concrete core
`Option::expect`. Verify the panic result projection and closed edges
before emitting. Keep each caller argument evaluation in place.
A denominator of zero reaches the original error continuation with
its exact packet. Ceiling helpers remain checked because their
subtraction can fail before division. Reject wide weights and
two-narrow-input candidates. Existing constant plans have priority.

* Below K, write x = qd + r. The quotient is qy + floor(ry/d).
  The residual product fits 128 bits. Two short divisions suffice.
  A final field split returns the correct Some or None even if
  the product of the quotient and weight exceeds one limb.
* At or above K, y < d bounds the result below 2^128. Divide
  the exact product once using an independently checked upper
  limit on either the quotient or the smaller of divisor and
  quotient. The product always fits 192 bits.

[Weighted.lean](Weighted.lean) proves soundness and completeness of
both schedules under the installed mathematical constraints. Arbitrary
division, split and comparison witnesses must recover the exact result.
[models.py](models.py) instantiates the actual limits for both backend
algorithms and checks all 1,048,576 reduced inputs. The Lean proof
depends on propext, Classical.choice and Quot.sound. It models the
arithmetic and constraints. Compiler analysis, generated Cairo wrappers,
Rust and the VM remain in the trusted boundary.

## Release and translation checks

109 generated tests passed on A/A and repeated A B B A. Exactly
103 used fewer steps, fewer checks and lower gas. Six rejected or
control forms were unchanged. For a u16 weight and d at least 2^64,
a single test went from 105 to 37 steps, 24 to 5 checks and 12,280
to 5,900 gas. Its holes rose from 1 to 13. Across the focused
suite, 76 cases added holes and 12 decreased them. Steps plus
holes never increased, though that sum is only a diagnostic.
These are targeted cases, separate from broad application results.

The 146 application cases, 738 active core tests, 78 earlier word
expression cases and seven compiled class controls were identical.
Three core print tests stayed ignored. Of 172 earlier commission
cases only the expected runtime zero-divisor panic changed resources,
from 60 to 27 steps, 9 to 0 checks and 11,780 to 5,400 gas.

[Encode.lean](Encode.lean) reconstructs the complete changed
standalone function, panic code and shared failure handler.
The first 151 words still implement the separately emitted generic
helper. These match the control apart from its relative call to
the relocated panic function. Its eleven hint bodies and offsets
also match, including the multiline witness. The changed suffix
is checked word for word with all hint strings and locations for
four typed weights and three constant scales. The resulting programs
are 268–277 words including the generic root, versus 170–171 before.
[translation.py](translation.py) also checks 179 rejected mutations
to branch offsets, instructions, arithmetic bounds, panic payloads,
each hint and each PC. The template reconstruction checks the tested
bytecode separately from the arithmetic proof. It does not give the
entire CASM language an operational semantics.

## Reproduction

From this directory run `python3 review.py` for retained receipts
and fresh Lean checks. For a fresh measurement, use clean workspace
trees named quantities and weighted at the two revisions above.
Build the exact dependency graphs in both with the following.

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

On a scratch checkout with new destinations and the pinned
workspace/base project, run these commands from this directory.

```sh
python3 ../../flow/staking_setup.py
python3 ../commission/link_tools.py control_links.json quantities words classes
python3 ../commission/link_tools.py links.json weighted words classes
python3 fixtures.py control.json --baseline quantities --candidate quantities
compare_weighted_release() { python3 "$@" --baseline quantities --candidate weighted; }
compare_weighted_release fixtures.py one.json
compare_weighted_release fixtures.py two.json
compare_weighted_release ../../language/examples.py language.json --application
compare_weighted_release ../../language/examples.py repeat.json --application
compare_weighted_release ../../global/compile.py classes.json
compare_weighted_release ../commission/fixtures.py commission.json
compare_weighted_release ../wordprices/fixtures.py wordprices.json
compare_weighted_release ../../flow/core.py core.json
python3 ledger.py --run ledger.json
python3 project.py --run project.json
python3 capture.py --run assembled.json
python3 models.py models.json
python3 translation.py proof.json
python3 review.py
```

Compiler checks passed with `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(125 tests).
