# Whole-function selection of bounded affine expressions

Before measurement, baseline perf/backend-capabilities
72046497258d0767c988aa2a0e360807827fad78. The generated digit encoder
materializes a bounded subtraction, duplicates it, performs a dead upcast
and adds a different literal. Hypothesis for lowering, Sierra generation
and the compiler host: synthesize a single equivalent typed operation from
a chain of bounded literal operations. Select only after comparing the
original and proposed closed functions with the actual backend. Account
for allocation-pointer alignment, CASM words, estimated gas and execution
components. Require arithmetic correctness before cost selection.

Keep every source panic, branch and effect. Only transform pure canonical
bounded operations with validated signatures and typed literal operands.
Keep shared intermediates when needed. No speculative change to control
flow, builtin use, ABI or the verifier. Check target availability, all byte
values, u128 boundaries, unsupported rewrites, malformed proofs and failure
payloads. Compare focused, default Starknet, Jezero account and class
metrics in ABBA order. Check actual emitted CASM with Lean where supported.
Risks include compile overhead, worse alignment on an individual path
despite an improved maximum, and an extra materialization on a shared use.
No change to the judge, gas tariff or VM.

## Staking consumer screen

Before the compiler timing screen, compare the pinned staking consumer
against capabilities with a same-binary control and two sets of three
ABBA cycles. Time fresh Cairo-to-Sierra compilation only. Check repeated
canonical program and printed CASM identities. Require both paired
directions to clear 3% and measured control variation before interpreting
a speed change. The search can spend extra time assembling a closed
function twice, even when no representation is selected.

## Results

Candidate perf/affine-selection 1af0652ceaad9b0ad59b4bb04c89e2b61425200c.
The one-commit patch applied to a clean baseline reproduced tree
7c1dc57cfd659cd124897fee667a12673f770dfb. The local format-patch file
results/affine.mbox has SHA-256 d19f814367f3c118f57cf6bbe712b1d75f7ef14187410a9ddd74b38a4dfd00f7.

On Apple M4 Max (14 logical cores), macOS 15.3.1, Rust 1.97.1,
Lean 4.36.0, an A/A control and two ABBA comparisons gave identical
repeated counters. The first comparison included the Starknet suite.
Each row sums four 64-input VM tests covering every byte, including
calls and assertions. A is the capabilities baseline, B is affine.
Gas is the test runner estimate. The words column is a separate static
measurement of the standalone compiled function.

| Case | Gas A → B | Steps A → B | Holes A → B | CASM words A → B |
|---|---:|---:|---:|---:|
| translate | 334800 → 258000 | 3352 → 2584 | 4 → 4 | 13 → 7 |
| scale | 334600 → 257800 | 3350 → 2582 | 4 → 4 | 12 → 7 |
| cancel | 283400 → 257800 | 2838 → 2582 | 4 → 4 | 9 → 6 |
| index | 334600 → 257800 | 3350 → 2582 | 4 → 4 | 13 → 7 |
| clip | 437680 → 409520 | 4020 → 3764 | 104 → 4 | 32 → 28 |
| stride | 360400 → 283600 | 3608 → 2840 | 4 → 4 | 15 → 9 |
| reverse | 458240 → 455680 | 4356 → 4110 | 24 → 14 | 34 → 32 |
| guarded | 534000 → 505840 | 4884 → 4638 | 254 → 24 | 53 → 49 |

34 of 37 focused cases used less gas. The three expected panic tests
retained their payloads and costs. No measured counter increased.
The stride expression became 55*x + 424, cutting instructions from
eight to five. The selector recomputes Sierra stores and function
metadata on both bodies. Repricing the serialized Sierra with the same
backend independently of the selection callback confirmed no increase
in static gas, builtin counts, steps, holes, AP change, statement count
or CASM words across these eight functions.

All counters matched for 738 active corelib tests (three existing
print skips), 87 Starknet tests and 37 Jezero SHRiNCS tests.
The seven class records matched, including selectors and ABI hashes.
There is no measured application benefit in this round.

Staking measured fresh compilation to Sierra, excluding rendering and
CASM compilation. Each cell is the median for a position over three
cycles, in milliseconds. Positive deltas mean slower.

| Run | A | B | B | A | B/A paired deltas |
|---|---:|---:|---:|---:|---:|
| A/A control | 3073.4 | 3062.2 | 3054.4 | 3062.4 | −0.36%, −0.26% |
| First | 3062.2 | 3069.4 | 3020.3 | 3104.3 | +0.24%, −2.71% |
| Second | 3038.1 | 3047.7 | 3046.3 | 3064.1 | +0.32%, −0.58% |

No timing conclusion cleared the threshold. Across revisions, original
Sierra text hashes differed. Canonical Sierra and printed CASM hashes
matched (533 functions, 84590 statements, 78176 CASM lines).

## Assurance boundary

Affine.lean proves interval safety for each checked intermediate and
equivalence of two valid chains sharing endpoints on a non-singleton
interval. It also proves monotonicity for nonnegative linear weights.
The compiler checks the endpoints of typed operations and validates
the proposed SSA graph. It only compares closed functions with complete
metadata and rejects resource tradeoffs. Functions with user calls or
GasBuiltin are excluded. A better component maximum does not guarantee
every path is cheaper. Gas exhaustion and prover time are outside scope.

translation.py checks the eight candidate outputs against independent
specifications. Five have Lean-checked instruction renderings and field
arithmetic. Two use the partition decoder. The remaining reverse function
must match a fixed listing whose branch and field equation are modeled in
Emit.lean. Negative checks corrupt six immediates and a frame reference.
The source mapping, decoder, fixed listing interpretation, compiler SSA
implementation and metadata solver remain trusted. This is a proof of
the arithmetic rule and selected translations, with no claim of complete
compiler verification.

## Reproduction

Run from the challenge root with assertions enabled. The first command
checks the saved receipts, invokes Lean and exercises the negative checks.

```sh
python3 rounds/affine/review.py
python3 -m unittest discover -s tests
```

For a fresh run use the pinned project setup from rounds/flow, including
workspace/base and the Jezero checkout, and clean Cairo checkouts at A
and B in workspace/capabilities and workspace/affine respectively.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in capabilities affine; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in staking classes signature; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
python3 rounds/flow/link.py workspace/affine workspace/affine-cost "$PWD/rounds/affine/cost.rs"
out=$(mktemp -d "$PWD/results/affine.XXXXXX")
python3 rounds/affine/bench_affine.py "$out/control.json" --baseline capabilities --candidate capabilities
python3 rounds/affine/bench_affine.py "$out/one.json" --baseline capabilities --candidate affine --application
python3 rounds/affine/bench_affine.py "$out/two.json" --baseline capabilities --candidate affine
python3 rounds/flow/core.py "$out/core.json" --baseline capabilities --candidate affine
python3 rounds/flow/signature.py "$out/sig.json" --baseline capabilities --candidate affine
python3 rounds/global/compile.py "$out/classes.json" --baseline capabilities --candidate affine
python3 rounds/affine/translation.py "$out/translation.json"
python3 rounds/affine/costs.py "$out/costs.json"
python3 rounds/affine/consumer.py "$out"
```
