# Dynamic split checks and unused span tails

Pre-pilot baseline 702024c5849cb95741915d1a7fbb9bccea080516. The caller
often observes one side of an immutable split. A successful prefix slice
proves that its checked subtraction and remainder slice succeed. When
only the tail survives, the original subtraction can decide prefix failure.
For exact-consumption checks compare the measured length with the split
only when both failures are preserved. Keep custom decoders, empty spans,
bad lengths, leading and trailing words, cursor state, panic order and
other effects observable. Preserve the explicit backend capability rollback.

Measure each mechanism separately. Use an A/A control and paired interleaved
release counters over hand-written and generated callers, hostile packets,
ABI, deployment size, full language and core gates. Check the inequalities,
the emitted paths and the effect of deliberately broken guards. Report all
regressions, including gas-sensitive consumers. No network or corelib change.

## Staged hypotheses

The first projection-only pilot also forwarded isolated slice lengths.
That caused +3 holes on a checked multi-cell width query while saving
three steps and no gas. Restrict forwarding to a prefix whose complete
suffix is eliminated. Retest without the standalone rewrite.

Next, a pop that only asks whether the suffix is empty can be replaced
by u32 equality after prefix success. Preserve the original prefix miss
separately. In a final, stricter case, if a header downcast, a short
payload and a trailing payload all return the same closed value without
effects, a single comparison between the header felt and actual remaining
length can establish all three properties. Equality exposes the original
snapshot. The comparison also rejects large hostile values without ever
wrapping them to u32. Record each variant separately and test observed
cursor, panic, gas and effect differences before adoption.

The first exact-frame pilot accepted closed errors only. It removed
the scalar header and slice checks in the standalone entry, but did
nothing extra inside the router loop. The generated early return also
carries the loop cursor and the output array. For phase D, permit
that state only when each direct input has exactly the same SSA identity
and position on all three rejected paths. Keep rejecting joins that
rename the state and independently test distinct arrays with matching
constructor types. All phase D receipts use this extended version.

## Developer effects

These compiler changes need no source annotation or new Sierra libfunc.
A decoder using only a length-prefixed payload can discard an entire
tail calculation. A consumer of the remainder can test for a short
prefix with the subtraction it already needs. A consumer of
`input.is_empty()` after a split can use a length equality. In particular,
the prefix can still panic even if a subsequent subtraction failure would
have returned `None`. The original miss edge is retained.

The stages below isolate the transformations on the same sources.

| Stage | Compiler | Change | Three u256 projections, CASM words |
|---|---|---|---:|
| A | `702024c58` | Preceding typed-span compiler | 287 |
| B | `16be9482f` | Single live view, dead suffix and width forwarding | 208 |
| C | `0ccce9917` | Suffix emptiness using the actual length | 168 |
| D | `983dbfadb` | Canonical exact frames and identical captured state | 168 |

The standalone exact Serde routine fell from 129 words at A and B
to 94 at C and 34 at D. Its three final paths have no hints or RC cells.
A zero-length input performs no header read. Otherwise, a single
comparison after the header pop establishes success exactly when the
header equals the remaining length. The returned span is the original
remainder. The previous successful path had to prove the downcast, the
prefix slice and, before C, the checked subtraction and remainder slice.

Measured in the release VM, with test scaffolding included, a checked
two-limb prefix of length 2 from three items used 51 → 39 steps and
3 → 1 RC cells at B. A requested prefix of 4 still panicked with exactly
`Index out of bounds`; that path used 50 → 48 steps and 11 → 1 holes.
A valid suffix-only query used 51 → 43 steps and 3 → 2 RC cells.
C reduced the exact-length success from 56 → 44 steps and 3 → 1 RC cell.

With 256 payloads in the constructed router workload, B took
17,706 → 15,402 steps to collect the bodies. Summing decoded lengths
took 17,995 → 14,923 steps, 1,942,980 → 1,599,940 estimated gas,
and 2,051 → 1,539 RC cells. The corresponding generated contract library
call including serialization and checking its answer took 54,209 →
51,137 steps. Reading a tag after each payload took 16,227 → 14,691
steps. C reduced the strict consumer from 18,985 to 16,425 steps.
D reduced that further to 13,097 steps. Overall the strict case used
31.0% fewer steps, 33.5% less estimated gas (2,024,690 → 1,346,290)
and 71.0% fewer RC cells (1,804 → 524). With generated dispatch,
serialization, VM library calls and result checks, this became
87,509 → 81,621 steps and 9,350,610 → 8,672,210 estimated gas.
The three entry selectors and ABI stayed identical. Serialized Sierra
size moved 834 → 809 → 792 → 784 words, CASM 1,840 → 1,739 → 1,665
→ 1,608 words. The compiled class hash changes.

| Compared with preceding stage | Fewer steps | Less gas | Fewer holes | Fewer RC cells |
|---|---:|---:|---:|---:|
| B | 72 | 73 | 59 | 32 |
| C | 62 | 95 | 74 | 41 |
| D | 54 | 54 | 35 | 53 |
| D against A | 148 | 149 | 117 | 86 |

Each row covers the same 157 targeted cases. None increased any
counter. The last row chains three paired comparisons after requiring
the intermediate pins, dependency hashes and complete VM and class
samples to agree. This is not an estimate of whole-language prevalence.
A separate five-test C/D comparison checks linear arrays that are
retained, swapped or independently selected on error. The shared case
loses both checks. The distinct-state cases keep the original cast,
prefix and u32 comparison. All five reduced steps and gas without a
counter increase.

For a check independent of the constructed cases, six unchanged tests
in the compiler's Starknet suite used less estimated gas at B. Five
also used fewer steps. Popping an L2 to L1 message took 243 → 219
steps, the full message test 737 → 692, and the events test 1,752 →
1,671. These are test-runner costs, not network transaction measurements.
All 59 language and 87 Starknet tests had identical counters from B
through D. In all three comparisons all 738 active core tests had
unchanged counters, with the same three printing tests ignored.
The lowering library passed 116 tests at B and C and 118 at D. All
three passed the repository formatting and lowering Clippy checks.

## Assurance boundary

* `Splits.lean` extends `../spanproof/Slices.lean` with the valid slice
  and subtraction identities, separate rejection variants and a field
  equality theorem for arbitrary result continuations, including unchanged
  linear state. A valid view has u32 length and the header is a canonical
  field element. The equality rejects large headers without truncation.
* `certificate.py` rebuilds raw instructions, relative calls, entry
  coordinates and the serialized hints from printed assembly. A release
  driver linked through Cargo fingerprints supplies the bytecode of the
  exact programs, including the panic helpers. Mutating any one word in
  a retained image must be detected.
* `paths.py` enumerates both outcomes of branches, even those with hints.
  It symbolically checks stack effects, return addresses, AP uniformity,
  range-check pointer progression, returned slices and exact panic data
  with Z3. All legal inputs have a feasible path using the printed hints.
  Removing one range check at a time yielded output counterexamples at
  12 of 18 sites at A, 9 of 12 at B and 7 of 8 at C and D. This diagnostic
  does not establish safe deletion of any remaining check in context.
* The replay models valid slice inputs, fresh allocation and standard
  instruction semantics. It checks specific compiled routines, not
  equivalence of every possible caller, the Rust matcher, a VM or a prover.
  Backend withdrawal, gas reads, absolute resource limits and class hashes
  can change with resource use. Programs that depend on these quantities
  need their own qualification. No fee or proving-time estimate is made.

## Reproduction

Release measurements on Apple M4 Max, 14 cores, macOS 15.3.1, Rust
1.97.1, Python 3.14.6, Z3 4.15.4 and Lean 4.36.0. The host had other
builds active. VM counters, output semantics and program sizes are the
metrics here. Elapsed time and compiler CPU time are outside this run.

From the challenge root, replay the retained evidence with
`python3 rounds/dynamic/review.py`. For a rebuild, use clean Cairo
worktrees under `workspace/elisionrun` named `spanproof`, `dynamic`,
`splitstrict` and `frameproof` for A through D. Full commit IDs are in
`review.py`. In each run

```sh
CARGO_BUILD_JOBS=1 cargo build --release --bin cairo-compile --bin cairo-test --bin sierra-compile --bin starknet-compile
CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
```

Use `python3 rounds/dynamic/review.py --rebuild` to repeat the assembly,
rollback and captured-state checks against the original pinned release
artifacts. The checker requires their exact hashes. To produce fresh
receipts use a separate copy of the challenge with empty result paths.
For each row `before after stage` below, run the commands beneath it.
The targeted order is four A controls followed by two ABBA pairs.
The broader tests run ABBA. No result file is overwritten.

```text
spanproof   dynamic      projection
dynamic     splitstrict  strict
splitstrict frameproof   field
```

```sh
python3 rounds/dynamic/run.py "$before" "$after" "rounds/dynamic/$stage-results.json"
python3 rounds/language/examples.py "rounds/dynamic/$stage-language.json" --application --baseline "elisionrun/$before" --candidate "elisionrun/$after"
python3 rounds/flow/core.py "rounds/dynamic/$stage-core.json" --baseline "elisionrun/$before" --candidate "elisionrun/$after"
```

Finish with `python3 rounds/dynamic/emit.py A spanproof` and equivalently
for B, C and D, then `python3 rounds/dynamic/state.py splitstrict frameproof`.
The normal target reproduces CLI Sierra. Removing snapshot-pop capability
restores A. Denying u32 equality restores B. Denying any of u32 conversion,
field subtraction or zero test restores C on the measured programs.
