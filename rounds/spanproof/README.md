# Local subspans and exact serializer cursors

Pre-pilot baseline dac5d1457af84d96ea6ade000213fd821147144d. Hypothesis:
typed values retained in the array-fact arena should also be available
through immutable local subspans and deserialization of nested calldata.
Prove each hit or miss with exact start and length information. Preserve
malformed payloads, hidden prefixes and suffixes, older snapshots, unknown
dynamic inputs, escaped data, cursor positions, panic text and effects.
Prefer existing operations and capability rollback. Avoid changes to
corelib, the ABI and the network.

Measure focused release A/A and A/B/B/A counters and an application including
the generated dispatcher. Report class size, eligibility failures and all
regressions. Include adversarial edge cases, Lean and generated artifact
checks, plus unchanged core, application and language tests.

## Result

Compiler B is 702024c5849cb95741915d1a7fbb9bccea080516. No corelib or
protocol modification. A and B each ran as separate release builds on
an Apple M4 Max (14 logical cores), macOS 15.3.1, Rust 1.97.1. These are
deterministic VM counters. Other jobs ran on this host. No elapsed-time,
fee, end-to-end proving or network claim is attached.

| Caller, 256 records | Steps A → B | RC A → B | Holes A → B | Estimated gas A → B |
|---|---:|---:|---:|---:|
| Fixed subspan, derived ticket | 41,848 → 24,440 | 3,076 → 772 | 1,282 → 2 | 4,666,270 → 2,497,950 |
| Framed ticket and trailing tag | 47,736 → 24,696 | 3,332 → 772 | 1,282 → 2 | 5,324,190 → 2,523,550 |
| Wallet routing and policy, returned Calls | 33,284 → 17,924 | 3,085 → 781 | 1,287 → 7 | 3,811,640 → 1,848,120 |
| Whole generated wallet dispatcher | 90,846 → 75,486 | 8,493 → 6,189 | 2,311 → 1,031 | 10,145,330 → 8,181,810 |

The first two workloads deliberately serialize and decode locally witnessed
records. The wallet constructs length-prefixed transfer calldata with a
routing word, parses it, enforces policy and returns actual account Calls.
The generated dispatcher includes encoding, ABI decoding, two library
syscalls on the large path and assertions. It saves 16.9% of steps and
19.4% of estimated gas. With one transfer, steps fall from 1,086 to
1,026. Empty wallets and adversarial externally supplied Calls retain
their counters. This is a test contract using the real Starknet compiler
and test VM. No network transaction was sent.

The wallet class shrinks from 715 to 687 serialized Sierra words and 1,460 to
1,364 CASM words. ABI and both selectors are unchanged. Every invocation
matches its expected LibraryCall count. A/A/A/A followed by ABBA twice
reproduced each result exactly. Of 159 focused cases, 149 reduce steps and
estimated gas, 134 reduce range checks and 17 reduce holes. No counter
increased. The set includes 128 generated grid cases over u32 and u256,
42 valid and 86 exact expected panics, including zero length, past-end
and maximum-u32 coordinates. Additional guards cover hostile lengths,
wrong snapshots, stale forks, hidden suffixes, retained cursor state,
partial decoding and earlier effects.

A separate ABBA run of all 738 active core tests saw 13 improvements
in steps, estimated gas and range checks and 12 in holes. None increased.
This includes span length (146 → 122 steps), out-of-bounds byte slicing
(229 → 181), array slicing (417 → 405) and debug formatting
(10,552 → 10,540). The other 725 cases, all 59 language examples and
all 87 Starknet application tests were unchanged. Three already ignored
printing tests stayed ignored.

## Mechanism and boundaries

* Array facts now compose exact half-open offsets into the same immutable
  arena. Checked host additions reject overflow. The bound is the visible
  end even after appends or nested pops. A miss takes the original failure
  edge. An escaped proper slice keeps its actual construction.
* A length measurement is indexed by its own SSA output. A request for the
  full range of the same snapshot can reuse the snapshot. Measurements
  from different arrays or sibling branches cannot justify that rewrite.
  Dead projections disappear only after checking predecessor counts,
  droppability and all other uses of the selected arm's outputs.
* Fully witnessed windows of length 1–12 may expose one extra scalar
  cursor reader per folding pass. The ordinary inliner maps its complete
  body and failure exits. Recursive, never-inline and non-scalar readers
  stay out. No matching by codec or field names is involved. Existing
  backend cursor capability rollback disables the optimization.
* Exploratory intermediate measurements in pilots.json include a negative
  result. Direct propagation alone leaves the fixed-subspan ticket at
  41,848 steps, framed ticket at 44,920 and wallet at 28,420. Exposing
  the bounded reader produced the final savings. These intermediate
  variants have no standalone release qualification. Full dynamic slices
  can lose a bounds check while retaining an array length computation.
  Unknown offsets, a single dynamic element and a zero-width escaped
  view still emit checked slices in trial.cairo. No fractional savings
  are assumed for checks that remain.
* Lean 4.36 verifies 12 statements in Slices.lean, including both range
  check branches for a canonical field representation, nonzero element
  width below 2^15 and u32 lengths. It also checks offset composition,
  hidden cells, framed payloads and residual data. The preceding arena,
  read and cast lemmas are replayed. This is a model of the relevant
  arithmetic and memory semantics. Rust matching and the compiler as
  a whole are outside the proof.
* emit.py checks every emitted CASM instruction for three arbitrary-input
  subspan projections including all return tags and cell offsets. Together
  they shrink from 522 to 22 words. Perturbing each numeric token by one
  in both directions rejects 96 mutations. Disallowing the cursor operation
  restores array construction and checks. The invalid zero-sized element
  fixture emits the same E2053 diagnostic. These checks concern valid
  typed values and sufficient gas, excluding gas introspection, precise
  exhaustion thresholds and class hashes.

## Reproduction

Check out the exact compiler pins into workspace/elisionrun/persistent and
workspace/elisionrun/spanproof. Build each with the release command below.
The lowering tests passed 115/115 with clippy and formatting checks.
From the challenge root, review archived receipts offline or add --rebuild
with both release trees present to recompile projection and capability
fixtures. Compiler and binary pins are machine-specific. Use fresh output
paths for new measurements.

```sh
# In each compiler tree
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
cargo build --release --bin cairo-compile --bin cairo-test --bin sierra-compile --bin starknet-compile
./scripts/rust_fmt.sh --check
cargo test -p cairo-lang-lowering --lib
./scripts/clippy.sh -p cairo-lang-lowering

# At the challenge root
python3 rounds/spanproof/review.py
python3 rounds/spanproof/review.py --rebuild
python3 rounds/spanproof/run.py /tmp/span-results.json
python3 rounds/language/examples.py /tmp/span-language.json --application --baseline elisionrun/persistent --candidate elisionrun/spanproof
python3 rounds/flow/core.py /tmp/span-core.json --baseline elisionrun/persistent --candidate elisionrun/spanproof
```
