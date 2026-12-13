# Decode through immutable span guards

Before measuring. Baseline compiler 07fe781fb2be8a7b4ab25533af8860ee6c7b6ed6.
The language benchmark spends roughly sixty VM steps per three-field
record in the 96-record case. Its Sierra includes a nonempty test
implemented as a snapshot pop, an out-of-line parser whose first operation
pops that same snapshot, and extra tag and cursor packing around each
record. Longer byte-span operations and bounds checks remain substantial
in the core library. Seek general optimizations that expose these
repeated immutable reads and their successful outputs across function
boundaries. Start with the records workload. A helper returning a cursor
and an enum may benefit from caller-side simplification despite exceeding
the ordinary isolated inline budget.

Only reuse outcomes with an identical concrete read, same immutable
snapshot and index in the correct order, and a dominating branch. Preserve
all cursor updates, especially partial consumption on malformed or
truncated input, every observed effect, user inline controls, panic
ordering and unknown branches. Reject non-copyable or unrecognized
operations. No changes to the VM, Sierra, core sources, benchmark judge,
tariffs or gas grouping. Monitor compile and bytecode expansion.

Use release ABBA, A/A, an independent failure and consumer fixture,
all 146 language and Starknet workloads and 738 core tests. Compare
success and failure costs, full resource counters, generated code and
machine-checked coverage. Include typed fields, multiple widths,
short and malformed records, disagreement on snapshots and indices,
observable failed updates and unrelated controls. Preserve negative
measurements and limit claims to observed cases.

## Implementation and choice

Compiler f3df15a2ff3891e0e3b3cb13fd2ae4d14e76c875. FuseCursorReads finds
an immutable cursor read repeated immediately inside a small leaf callee.
It requires the identical snapshot and concrete front or back read, one
exit per variant, immediate result matching and exclusive continuation
uses of the returned cursor. Inlining uses the existing mapper. Matching
and forwarding expose the direct paths. The recognizer accepts at most
one site per caller, a default inline policy, and bounded non-recursive
leaves. It excludes specialized callees, distinct cursors, and a live
cursor on both continuations. Snapshot contents are immutable. Reusing
the read leaves subsequent field validation and partial consumption in
place. This is a narrowly specified optimization for a general IR shape.
There is no name or record layout check.

The post-implicit tail split can now forward a small call-only tail with
three or more merged arguments in loops up to 32 blocks. Splitting keeps
the existing post-implicit policy and the previous bound on storage tails.
The pre-implicit metering policy is unchanged.

Exploratory single-run deltas in pilots.json informed the code size choice.
These are engineering observations from temporary builds, excluded from
the accepted measurements. Initial fusion took 4,731 steps on records_96.
Branch cleanup reached 4,203, then forwarding the tail reached 3,819.
Fusion later in the pipeline kept a separate first iteration at 3,840
steps and 434 CASM words. Relaxing the specialization threshold also
duplicated the body at 3,821 steps and 376 words. The selected compact
version keeps the normal specialization cutoff. The initial zero
accumulator now often fails to justify a second copy. On an empty input
this costs a step, and the first active item can require an extra check
per accumulator.

## Paired measurements

Apple M4 Max, 14 cores, macOS 15.3.1, Rust 1.97.1. Release ABBA with a
fresh process per arm. These are VM and runner gas counters, with no
claim about host runtime, compiler latency, billed fees or prover time.
The independent 53-case suite includes a four-field report accumulating
both amount and fee, six explicit control paths or inputs in addition
to cursor cases, partial reads, exact panic expectations and numeric
limits. Source and binary digests are in the measurements.

| Case | VM steps | Memory holes | Range checks | Estimated gas |
|---|---:|---:|---:|---:|
| Three-field records, 96 | 5,976 → 3,819 | 95 → 1 | 529 → 529 | 640,270 → 418,830 |
| Mixed payments, 96 | 7,456 → 5,087 | 217 → 1 | 755 → 755 | 804,610 → 561,450 |
| Filter, 96 | 4,264 → 4,126 | 70 → 1 | unchanged | 449,950 → 435,460 |

All 738 active core library tests pass, with three upstream ignores. Only
test_fill_inputs_loop changes, from 154 to 145 steps and 18,292 to 17,392 gas.
All 87 Starknet cases are unchanged. Of 59 language cases, 11 improve
steps and estimated gas. Empty records cost 39 → 40 steps and 3,870 →
3,970 gas. One enabled record costs 98 → 82 steps with 6 → 7 range
checks. Both malformed and truncated inputs retain the expected panics
at lower cost.

The independent gate repeats byte-identically in one.json and two.json.
Control A/A is stable. Of 53 cases, 33 improve steps, 34 improve gas.
Three variants of the empty report cost 41 → 43 steps and 4,070 → 4,270
gas. Twelve cases add two range checks. Three successful one-record
decode paths increase holes from 9 to 11. The ten observable cursor-state
tests and six disagreement, pinned and moved-input controls are unchanged.
The standalone records body shrank from 356 to 224 CASM words, payments
from 444 to 295. The module with multiple consumers sharing an existing
decoder grew from 368 to 451. The size guard limits each site, with no
whole-program size guarantee.

## Assurance

Cursor.lean proves reuse of a pure immutable read with arbitrary subsequent
observations, canonical narrow-field acceptance and rejection without
trusting witness hints, a checked-add split and recursive argument layout.
validate.py matches offsets, branch targets and stack references in
after.casm and emits Lean obligations for the observed u16 and u64
constants and both recursive transfers. The replay rejects 790 altered
records over 83 selected instructions. The generic tail proof is reused
from rounds/balances/loops. This checks selected sequences and assumptions
on incoming machine state. It does not verify the Rust implementation,
the entire program, hint execution, arbitrary bytecode or low-gas
equivalence. The exact expected panic data and remaining cursor lengths
are independently exercised in Cairo.

## Reproduction

Use clean checkouts of the two commits under workspace/pipeline and
workspace/elisionrun/decoding. In each run

```sh
cargo build --release --locked -p cairo-compile -p sierra-compile -p cairo-test \
  --bin cairo-compile --bin sierra-compile --bin cairo-test
```

Run the candidate compiler checks in its checkout

```sh
cargo test --release --locked -p cairo-lang-compiler -p cairo-lang-lowering --lib
./scripts/clippy.sh -p cairo-lang-compiler -p cairo-lang-lowering
./scripts/rust_fmt.sh
```

From the challenge root, replay the checked-in counters and Lean checks
with Python assertions enabled and Lean 4.36.0. Add --rebuild when using
the recorded local compiler binaries. emit.py when run alone writes
exclusive output files in its own directory. For fresh ABBA reports use

```sh
python3 rounds/decoding/review.py --rebuild
out=$(mktemp -d)
set -- --baseline pipeline --candidate elisionrun/decoding
python3 rounds/decoding/cases.py "$out/control.json" --baseline pipeline --candidate pipeline
python3 rounds/decoding/cases.py "$out/one.json" "$@"
python3 rounds/decoding/cases.py "$out/two.json" "$@"
python3 rounds/language/examples.py "$out/language.json" --application "$@"
python3 rounds/flow/core.py "$out/core.json" "$@"
```
