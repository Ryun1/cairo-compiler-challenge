# Consumer-side elimination of intermediate decoder results

Hypothesis before implementation. On default compiler
dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91 repeated unguarded decoding
of structs and enums can pay for constructing an intermediate Option,
returning it with an updated cursor, matching it immediately, and only
then appending or using the payload. In recursive container and iterator
adapters these costs repeat per element. Explore general forwarding of
typed continuations, preserving failed partial cursor updates even when
both arms observe state.

Require exact type, ownership, alias and dominance checks, no synthetic
network operations or user-facing flags, no elimination of value checks.
Keep opt-out inline annotations and code growth bounded. Use release ABBA
and A/A, scalar and compound records with independent oracles, partial
reads, malformed fields and lengths, nested and mixed controls, the
unchanged language/Starknet application and core library suites, and
emitted code checks with Lean for the chosen generalization. Preserve
adverse measurements and scope conclusions to actual workloads.

## Candidate and limits

Apply the combined diff from the above baseline to
`0d60b04270991ff22d47b6f1159f78fbabc3cc00` (tree
`ca96a3fd2025d85480ffce448a11cb5e73ab74c9`). The intermediate commit
`bea3bc65705699862136ab8e3e7c18cb4bcf06fb` is **rejected alone**.
An isolated Git index reproduced the combined tree from the baseline diff.

The extra default inlining policy runs after CSE, preferring eligible
guarded reads as before. Without a guard it requires an immediately
matched result, direct recursion carrying the returned cursor, an
immutable first pop, a nonrecursive semantic leaf and at most 48 blocks
and 96 statements in the callee. Its externs may only pop snapshots,
test zero, downcast, split a felt into u128s, subtract field tags or
invert booleans. There is at most one expansion at this phase per
function. The compiler retains every read, scalar check and discriminant
comparison, and changes typed variant exits into direct control transfers.
All users of the returned cursor must lie under exactly one selected arm.
A new SSA name separates the cursors when both arms consume it. Joining
before observation, divergent types, coupons, specialization wrappers,
non-copyable cursors and never-inline annotations exclude the rewrite.

This qualification targets ordinary functional behavior with enough gas.
It does not establish equivalence for programs observing available gas,
at the out-of-gas boundary, or for class hashes and code layout. Excluding
nested slices protects the measured ABI case, not every possible gas read.
The code growth budget is local. Shared decoders may still grow callers.

## Repeated results

On Apple M4 Max, 14 logical cores, macOS 15.3.1, rustc 1.97.1,
`RAYON_NUM_THREADS=1`, optimized binaries, default backend, including test
setup and checks on both sides. A is the unmodified baseline, B the
restricted revision. Both independent A B B A runs agreed exactly. The
A A A A control was unchanged. Gas here is the test runner estimate.
There is no wall time or actual prover throughput claim.

| 96-record operation | Steps A → B | Gas A → B | Holes A → B | Range checks A → B |
| --- | ---: | ---: | ---: | ---: |
| Decode and settle four action variants | 7,805 → 7,109 | 976,350 → 742,590 | 1,198 → 142 | 434 → 434 |
| Decode and aggregate active invoices | 8,289 → 7,425 | 886,980 → 794,680 | 112 → 112 | 731 → 731 |
| Decode action array, check trailing input | 5,020 → 4,324 | 686,570 → 452,810 | 1,057 → 1 | 293 → 293 |
| Decode invoice array, check trailing input | 5,832 → 4,968 | 622,950 → 530,650 | 1 → 1 | 485 → 485 |
| Round trip signed i32 records | 14,190 → 13,326 | 1,484,670 → 1,393,470 | 1 → 1 | 871 → 871 |
| Round trip unsigned u128 records | 13,902 → 13,038 | 1,482,750 → 1,357,950 | 1 → 1 | 775 → 775 |

Of 104 original cases, 90 took fewer steps and less estimated gas,
79 reduced holes and 44 reduced total test range checks. No counter
increased. Tests include empty arrays, noncanonical true flags, failed
casts, malformed tags and lengths, truncated records, retained suffixes,
exact panic strings, nested arrays and an explicit never-inline control.
A separate 21-case A A A A and A B B A covers signed and wide boundary
values and nested spans. Fourteen improved, seven unchanged including
all five nested cases. No worse counters. All 59 language, 87 Starknet
and 738 active core tests were unchanged over A B B A. Three print cases
remain ignored. The release Rust compiler and lowering tests passed
(23 + 99), as did formatting and scoped Clippy.

The standalone CASM sizes fell from 409 to 393 words (actions), 259 to
239 (invoices), and 1,317 to 1,281 (both consumers). Action and invoice
decoders still have 6 and 4 static snapshot pops respectively. Both lost
one per-record function call.

## Rejected generalization

`pilot/rejected.txt` records the actual failure of the unchanged
`test_validate_gas_cost` (86/87 passed). The test calls
`withdraw_and_get_available_gas` around building and serializing calls
and calling the ABI validation entry. Its fixed gas equality caused a
real panic. This is observable even though the underlying call succeeded.
The test source in each compiler checkout is unchanged.

In one temporary copy, forcing its diagnostic by replacing the last
expected value with 123456 exposed exact readings. A and the restricted
candidate both reported 3930, 27470, 105800. The unrestricted pilot
reported 3930, 27470, 103000. A second copy required a nonzero entry cost
instead of the exact equality to isolate the successful path. Its complete
test cost was 537 steps, 5 holes, 44 range checks and 57,300 estimated gas
for A and the restricted candidate, and 515 steps, 3 holes, 44 range checks
and 54,500 estimated gas for the pilot. Both diagnostics ran A B B A per
candidate. Neither is a substitute for the unchanged application gate.

## Assurance and reproduction

`Forward.lean` proves forwarding for arbitrary two-way exit trees and
sequences with a transition bound. A separate check instantiates a Lean
relation on actual observations extracted independently from the saved
CASM by `replay.py` and `verify.py`. It checks all 8 invoice and 15
action symbolic exits for a single admitted iteration. The records
include zero/nonzero path predicates, non-metering range-check terms,
reads, writes, cursor and stack results or exact next-iteration arguments.
The layout check covers the range-check pointer, output increment, count
decrement and failed suffix as well as successful transfers. Changing
every reached candidate stack operand by ±1 exposed 1,062 discrepancies
or rejected instructions across 284 instructions.

The trusted Python extractor interprets the supported CASM subset with
linear expressions modulo the Cairo prime. It treats hints as untrusted,
branches nondeterministically on free witnesses, assumes normal disjoint
input, output and builtin segments, and projects away the gas value and
withdrawal check. This compares feasible and infeasible symbolic paths.
It does not verify the extractor, wrapper, instruction encoding, compiler
implementation, or complete VM. Lean used only propext and Quot.sound.

From the challenge root, run `python3 rounds/serde/review.py` against the
committed records. Add `--rebuild` with pinned release tools installed in
`workspace/commerce`, `workspace/elisionrun/serde` and
`workspace/elisionrun/serde-fields` to recompile the artifacts and replay
the separate gas probes. Build each pinned checkout with
`cargo build --release --locked -p cairo-compile -p sierra-compile -p cairo-test`.
Use fresh output paths for additional trials.

```sh
python3 rounds/serde/cases.py /tmp/records.json --baseline commerce --candidate elisionrun/serde-fields
python3 rounds/serde/widefields.py /tmp/wide.json --baseline commerce --candidate elisionrun/serde-fields
python3 rounds/language/examples.py /tmp/language.json --application --baseline commerce --candidate elisionrun/serde-fields
python3 rounds/flow/core.py /tmp/core.json --baseline commerce --candidate elisionrun/serde-fields
```

Replace the candidate with commerce for A A A A, or elisionrun/serde for
the discarded pilot. The latter is expected to fail the application suite.
