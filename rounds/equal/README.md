# Scalar collection equality

Before pilots. Try avoiding two independent cursor updates and recursive
transfer per element of canonical scalar equality. First measure simple
ordered unrolling and fixed-size multi-pop in a throwaway corelib. The
application goal is Span and Array equality of bytes, signed and unsigned
integers, felt and full words. Keep unequal lengths checked first.
Compare strictly left to right, stop at the first mismatch, return the
same result at exhaustion, preserve custom comparators and failure
behavior, and gate introduced operations by target support. If grouping
would change a public metering choice without consent, require opt-in.
Do not treat source pilots over all comparators as a qualified solution.

Baseline compiler `c06331688d5c1b677c9b4969c330dbb34461ab03` with
optional separate follow-up on corelib `5548d5c04`. Record size, early
mismatch, small cases, offsets and tails as well as long successful
inputs. Require release A B B A repeated with A A A A, same source,
broad core and Starknet suites, adversarial cases, Lean and independent
artifact inspection before promoting a candidate.

## Short-path follow-up, before testing

The eight-at-once release passes core and Starknet smoke tests, but
the initial broad run found many short regressions, particularly on
event fixtures. Test guarding the first batch on its remaining length
and going straight to the scalar tail below eight entries. Preserve
the direct empty/head mismatch and the exact fallback for custom
PartialEq. Keep the first result and include class size, range checks
and real caller effects as rejection criteria. Gains in language
prefix/filter assertions are not production loop gains.

## Outcome

Keep the [two-pair follow-up](pairs) as the stronger opt-in design.
Neither experiment changes default metering. The corelib uses the
explicit configuration `scalar_span_eq: "batch8"`. Only in that mode
does PartialEq gain a defaulted `supports_batch_equality` method.
It returns false for existing custom implementations and true for the
core u8–128, i8–128, felt252 and bytes31 comparators. A new custom
implementation may choose to opt in itself. Existing implementations
need no edits. A program with gas-sensitive logic should leave this
mode off. Handing the flag directly to a compiler is a caller choice.
The public client in `driver.rs` enables it only on request and when
the selected OptimizationTarget reports multi-pop support. It also
exercises a target missing the operation. No compiler code, VM or
network instruction changed in this round.

The first corelib candidate `bf3bb92ef34a4cee36b56789f332de7a195bb24d`
compares lengths and the first element directly. A successful pair
enters a recursive function operating on two spans. Each iteration
consumes eight pairs using immutable multi-pop, compares the values in
order and recurses only after eight matches. When there are fewer than
eight elements left, a failed multi-pop does not advance the cursor.
A scalar helper finishes the remaining pairs. A comparison returning
false skips the remaining calls. Arrays use their span view.

The three projects use the same release sidecar linked against the
compiler at the first candidate revision. Both candidates only differ
from the reference in corelib sources. Each arm resolves corelib from
its clean working tree. The counters include test setup. The estimates
below are test-runner gas, with execution steps, range checks and holes
from the VM. The host is an Apple M4 Max, 14 logical cores, macOS
15.3.1, Rust 1.97.1 and Lean 4.36.0. No network fees or proving latency
were measured.

| Full operation | Scalar steps | One pair | Two pairs |
|---|---:|---:|---:|
| Equal 96 u64 items | 2,359 | 1,244 | 1,237 |
| First mismatch in 96 u64 items | 446 | 428 | 428 |
| Last mismatch in 96 u64 items | 2,346 | 1,233 | 1,226 |
| Equal 257 u64 items | 6,223 | 2,987 | 3,081 |
| Two 1,024-felt spans through ABI | 23,687 | 10,863 | 10,856 |
| Two 257-u64 arrays through ABI | 17,096 | 13,867 | 13,961 |
| Pop-log Starknet fixture | 382 | 424 | 318 |
| 738 active core tests, summed once | 501,075 | 497,343 | 496,750 |
| Two-method class, Sierra words | 454 | 687 | 735 |
| Same class, CASM words | 849 | 1,226 | 1,309 |
| Four-type program, CASM words | 577 | 1,284 | 1,444 |

The typed suite exercises lengths 0–18 and boundary sizes through
257, all 26 possible early failures within a 26-item span, offset views
for each signed and unsigned type, extrema, independent allocations,
and comparators that invert equality, panic on a later element or read
gas. The 99 ABI cases go through generated Starknet external wrappers
on independent serialized inputs. They include unequal lengths and
head, middle and tail mismatches. The one-pair design improves steps
and gas for 174 of the 243 typed tests with no step or gas regressions
but adds one range check in 26. In the ABI tests 64 improve and 14
regress by up to five steps. Of 59 language and 87 Starknet tests
seven improve and 24 regress. In core 50 improve in steps and 30
regress. Gas improves in 50 and regresses in 33.

Each variant has two identical A B B A runs for the typed and ABI
suites and a control with the flag absent. Both controls agree exactly
with the reference A A A A runs in this directory. The language,
Starknet and core suites have one A B B A each, including every
active core test. Three printing tests remain ignored. Raw compiler
IDs can shift as declarations change. With the feature disabled, or
an unsupported target selected in the driver, name-resolved Sierra,
CASM, class hash, ABI and function selectors agree with the reference
for the recorded programs. The custom-comparator program preserves
named Sierra and CASM even when batching is enabled.

## Proof and independent checks

`Ordered.lean` proves the equivalence of the one- and two-pair
schedules for arbitrary comparator state and stops, including a trace
or panic payload. It proves field difference equations for admitted
one-cell span lengths under 2^64, scalar u64 comparisons, withdrawals
and both outcomes of an eight-cell read, even with an arbitrary hint.
It assumes valid immutable input memory and abstracts away metering
from the comparison trace. It does not assert equality of minimum gas
or observable gas.

`replay_equal.py` checks the emitted u64 CASM from entry through the
first recursive transfer, each possible mismatch within one eight-cell
invocation, the short suffix, and both out-of-gas continuations. It
symbolically checks operand addresses, return values, AP and FP,
withdrawal and refund expressions, builtin writes, read order and panic
payload. The Python decoder and link to Lean's arithmetic assumptions
are trusted. It ignores hint text and exercises both branch choices.
This covers 216 instructions on 22 paths before the second direct
comparison, then 241 on 25 paths. Among 962 and 1,074 one-unit
operand mutations, three in each program leave the same symbolic
panic-buffer pointer at both addresses. The other edits were detected.
This does not prove the full compiler, VM, all type specializations
or the assembly of an arbitrary downstream contract.

`pilots.json` records exploratory release runs, with the source hash
for each case set and the CASM hash of the four-type size probe.
Plain and scalar tried ordinary loops. Grouped used multi-pop in a
loop. Pair and unwrap tried recursive comparison. Packed tried direct
recursive groups. Gate and front tried length and first-pair checks.
The suffix number is the comparison width. A chained boolean OR
performed worse than separate early returns. Initial generic
destructuring tried to drop T and failed type checking. Taking
snapshots lowered without that bound. Pilot sources differ from the
final implementation and their figures do not constitute controls.

## Reproduction

For offline review run `python3 rounds/equal/review.py`. For a live
replay, check out the reference, one-pair and two-pair revisions into
`workspace/spectrum`, `workspace/elisionrun/equal` and
`workspace/elisionrun/eq-pairs`. Place the public client in the sibling
`eq-tests` directory so corelib discovery uses the working directory.
Binary hashes are host-specific. The following commands use fresh
output paths and preserve the records. The link step builds the
release tools and client. Source checks included cairo-format on the
changed files, scripts/rust_fmt.sh --check, scripts/clippy.sh -p
cairo-format, and isolated-index application of each diff to the base
with a tree hash comparison.

```bash
mkdir -p workspace/elisionrun/eq-tests
python3 rounds/flow/link.py workspace/elisionrun/equal workspace/elisionrun/eq-tests/driver "$PWD/rounds/equal/driver.rs"
python3 rounds/equal/review.py --rebuild
out=$(mktemp -d)
for suite in typed abi; do
  python3 rounds/equal/measure_pairs.py "$suite" identity "$out/$suite-identity.json"
  for variant in single pairs; do
    args=()
    if [ "$variant" = pairs ]; then args=(--pairs); fi
    python3 rounds/equal/measure_pairs.py "$suite" control "$out/$variant-$suite-control.json" "${args[@]}"
    for trial in one two; do
      python3 rounds/equal/measure_pairs.py "$suite" paired "$out/$variant-$suite-$trial.json" "${args[@]}"
    done
  done
done
for suite in core language; do
  python3 rounds/equal/measure_pairs.py "$suite" paired "$out/$suite-one.json"
  python3 rounds/equal/measure_pairs.py "$suite" paired "$out/pairs-$suite-one.json" --pairs
done
```
