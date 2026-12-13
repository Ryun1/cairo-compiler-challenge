# Interprocedural unsigned representations inside products

Baseline perf/field-representation 4243fdf4e0fb52f980ad9b194ab85b184edbcfeb.
Before measuring, the hypothesis is that materializing narrower typed SSA
arguments across calls through structs, tuples, fixed-size arrays and
field elements removes unnecessary checked operations inside non-inlined
helpers. Use the current specialization size gate. Verify the order and
types of all operands, preserve signed and unrestricted values, exclude
linear and snapshot projections and require recursive layouts to remain
closed. Guard against exponential expansion of shared product graphs.
Keep public ABI, observable writes and panic payloads unchanged.

Compare fresh ABBA runs against the previous compiler, A/A control,
repeat, independent Python sums and effects, corelib and Starknet tests,
SHRiNCS validation, class sizes and staking. Include mixed narrow and wide
callers to expose code growth. Check restoration and call semantics in
Lean and compare generated CASM with source-level contracts. No judge,
Sierra, VM or tariff change. Cost risks include increased code size, spills,
and duplicated specializations even when the local size gate passes.

## Follow-up on code growth

The first size comparison found a mixed recursive class growing from 716
to 794 CASM words and three mixed classes with larger Sierra. Before
rerunning these fixtures with the size-aware CLI, expect it to recover
the original wide programs for mixed entry points, keep the narrower
struct-only and recursive-only programs, and prefer the wide program
for the field-only tradeoff unless the CASM limit excludes it. Compare
the actual Sierra programs, interfaces and entry points. Test the
boundary where neither program fits.

## Measurements

Candidate perf/aggregate-ranges at `9956de4c06f1089fd0064e155ba907b687d17023`.
Patch replay on the previous compiler reproduced tree
`ddc2d05eb41c90011a194ce23afcbe4a7870fe27`. All runner comparisons used
release builds on an Apple M4 Max (14 logical cores), macOS 15.3.1,
Rust 1.97.1 and Lean 4.36.0. Each comparison interleaved A B B A with one
Rayon thread. The A/A control matched. Both focused comparisons agreed
and both complete signature receipts matched byte for byte.

The following constructed workloads retain a call to a helper. Costs
include assertions and the runner harness. Each of the first two rows
shows the result for each layout individually. All four layouts used
the same 64 sets of inputs, with all six pairwise results computed
independently in Python.

| Workload | Steps A → B | Estimated gas A → B | Range checks A → B |
| --- | ---: | ---: | ---: |
| Nested struct or fixed array of widened u64 values | 5748 → 3188 | 698860 → 318700 | 768 → 0 |
| Tuple or four separate felt252 values | 4980 → 3188 | 658540 → 318700 | 768 → 0 |
| Tuple recursion, 256 iterations | 6179 → 4643 | 689550 → 500110 | 1025 → 513 |
| Shared tuple used twice and retained by caller | 115 → 72 | 13340 → 7100 | 12 → 0 |
| One unrestricted field input, including field wrap | 84 → 72 | 10810 → 8890 | 12 → 6 |
| Ordered array writes around recursive calls | 478 → 448 | 49940 → 46240 | 32 → 22 |
| Checked accumulator overflow with expected payload | 104 → 83 | 11140 → 9890 | 12 → 6 |

Twelve of 16 focused cases improved with no measured counter increases.
At depths 0, 1, 2, 64 and 256 the recursive saving was exactly six steps,
740 estimated gas and two range checks per iteration. A changing recursive
input kept the entire original CASM listing. The unrestricted caller and
overflow case retained the original results.

There was no incremental resource improvement in the unmodified 87
Starknet tests, 738 active corelib tests (three existing skips) or 37
SHRiNCS tests. The seven existing class records and the canonical staking
Sierra and CASM outputs matched. Compiler format and Clippy checks passed,
as did 399 release tests with one ignored doctest. There are no compilation
latency, on-chain fee, network admission or proving-time claims here.

### Deployment tradeoffs

Ten additional contract fixtures preserved ABI and external selectors
with the same class compatibility. All wide-only and changing-input
controls were unchanged. These are serialized Sierra and CASM bytecode
word counts. The last column is the observed selection by the candidate
CLI with `--optimize-class-size`, matching the corresponding normal
program, ABI, version and entry points by digest.

| Exposed entry points | Sierra A → B | CASM A → B | Size-aware choice |
| --- | ---: | ---: | --- |
| Nested, narrow only | 341 → 333 | 566 → 309 | B |
| Nested, both | 407 → 495 | 842 → 838 | A |
| Field, narrow only | 312 → 334 | 517 → 309 | A |
| Field, both | 355 → 442 | 665 → 661 | A |
| Recursive, narrow only | 300 → 294 | 443 → 398 | B |
| Recursive, both | 360 → 395 | 716 → 794 | A |

Making both helpers reachable can increase class size with the default
policy. The existing whole-class option compared both representations
and avoided every observed increase. For the field-only case a CASM
ceiling of 309 selected B, while 308 rejected both. This comparison
measures deployment choices. The execution figures above use the default
policy. The size-aware variant can give up those execution savings.

## Assurance and boundaries

The compiler follows explicit unsigned SSA inputs into copyable, droppable
structs, tuples and fixed arrays. It checks field types in declaration
order. Each destination is a wider unsigned type or the Cairo field.
Reconstruction uses the existing specialization signature and total
upcasts. Re-entry must match the chosen layout exactly. Unsupported
layouts, target settings and failed size gates retain ordinary calls.
The per-call product budget of 64 counts all traversed child slots even
when repeated. Arrays with 64 versus 65 elements and arrays of shared
pairs with 63 versus 66 slots exercised both boundaries. Above each limit
the full CASM matched A. The first inspection incorrectly inferred entry
arity from the first CASM read. Argument scheduling can move that read,
so budget.py now compares actual Sierra entry signatures.

Product.lean proves that decoding a valid packed argument reconstructs
the original nested value, preserves every suffix and has a unique result.
It also proves preservation of returned and panic values, state and
timeouts for any finite depth under the recursive call invariant.
Field.lean checks the field sum and conversion separately from checked
u64 addition. The existing calls interpreter checks word offsets, argument
reads, relative call, modular arithmetic, return values and success tag
for the four reachable wrapper/helper pairs. The verifier rejects a
same-width argument swap, an operand change, a wrong call offset and a
corrupted tag. Unreachable wide helpers contain multiline hints, which
are kept as opaque markers. The reachable decoder rejects any such hint.

The correspondence between source and mathematical model, valid input
witnesses, SSA and ownership information, Rust implementation, CASM
decoder, corelib and VM remain trusted. These proofs cover the modeled
transformation and selected reachable arithmetic sequences. They do not
establish whole-program or gas-exhaustion equivalence.

## Reproduction

Run `python3 rounds/aggregate/review.py` from the challenge root for saved
receipts and fresh Lean checks, and `python3 -m unittest discover -s tests`
for challenge tests. For fresh measurements use the flow setup, workspace/base
and adjacent Jezero checkout from rounds/affine, with workspace/lift and
workspace/aggregate at A and B respectively. The class drivers use the
pinned Jezero commit recorded in classes.json and sig.json.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in lift aggregate; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/aggregate.XXXXXX")
python3 rounds/aggregate/bench_products.py "$out/control.json" --baseline lift --candidate lift
python3 rounds/aggregate/bench_products.py "$out/one.json" --baseline lift --candidate aggregate --application
python3 rounds/aggregate/bench_products.py "$out/two.json" --baseline lift --candidate aggregate
python3 rounds/flow/core.py "$out/core.json" --baseline lift --candidate aggregate
python3 rounds/flow/signature.py "$out/sig.json" --baseline lift --candidate aggregate
python3 rounds/flow/signature.py "$out/sig2.json" --baseline lift --candidate aggregate
python3 rounds/global/compile.py "$out/classes.json" --baseline lift --candidate aggregate
python3 rounds/aggregate/translation.py "$out/translation.json"
python3 rounds/aggregate/consumer.py "$out/staking.json"
python3 rounds/aggregate/sizes.py "$out/sizes.json"
python3 rounds/aggregate/compact.py "$out/compact.json"
python3 rounds/aggregate/budget.py "$out/budget.json"
python3 rounds/aggregate/review.py "$out"
```
