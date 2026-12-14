# Contiguous reads from immutable spans

Recorded before implementation, baseline
`983dbfadb7f4f017b8baac9da60b152d067bf3ee`. Lowering a fixed prefix
like `(*span.at(0), *span.at(1), *span.at(2), *span.at(3))` still
produces an initial checked pop and three independent checked indexes.
The fallible `.get(i)?` form shows the same pattern when all failures
reach the same empty result. Replace a run with one existing
`array_snapshot_multi_pop_front` operation and unpack the immutable
elements. The compiler must preserve success for longer inputs,
snapshot offsets, element order and type, all failed callers and panic
payloads, user calls, destructor behavior and mutable ownership.

Try the default metered policy only for complete consecutive reads,
with the same original array and no intervening effects. Keep all
failure arms unless they forward to one proven common continuation.
Decline mixed lengths, missing indices, live mutable state or ambiguous
ownership, and check target capabilities. Include short reads,
nonzero offsets, multi-cell values, out-of-order or repeated reads,
and distinct failure semantics. Compare repeated ABBA release counts
and class sizes for parser and dispatcher workloads, broad suites,
rollback, independent Lean and machine-code replay. Report increases
and malformed input behavior separately from successful long frames.

## Decision

Candidate `f714c16661c61e02f63b6b7bb16c77a90333f776` enables the
pass with ordinary optimizations on compatible backends. It introduces
no new Sierra operation. The pass runs after statement reordering and
before gas redeposit. It recognizes an initial immutable front pop with
a dead cursor and subsequent private constant-index gets. Every failure
must jump to the same continuation with no work or arguments. Every
success must have a single predecessor, and every selected box must be
opened exactly once on the final success path. Only unboxing and desnap
may precede the last unbox. The planner accepts 3–16 consecutive reads
of positive-sized elements with at most 64 aggregate cells. It checks
the fixed-array witness, signature, implicits and target support before
using the existing multi-pop and destructuring an immutable snapshot.

The emitted read can replace many checks with one. It also replaces the
first pop's free zero-length test. **An empty access uses one extra step
and one extra range check**. Failure on a later field avoids separate
checks. Infallible-looking `.at()` calls can panic, and AP balancing may
increase holes on a successful path. Record this tradeoff alongside the
step and gas improvement.

## Release measurements

Normal metering on Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust
1.97.1, Python 3.14.6 and Lean 4.36.0. Other jobs ran concurrently. This
measures deterministic runner resources, with setup and assertions,
plus serialization, LibraryCall and result decoding on dispatcher rows.
The eight-word settlement records are synthetic application workloads.
No live storage, network fee or proof-time claim is made.

| Case | Execution steps | Estimated gas | Range checks | Memory holes |
|---|---:|---:|---:|---:|
| Totals, 256 records | 37,989 → 25,957 | 4,184,370 → 2,899,250 | 5,508 → 3,972 | 2 → 2 |
| Expired, 256 records | 36,961 → 24,929 | 4,045,730 → 2,760,610 | 4,996 → 3,460 | 2 → 2 |
| Truncated last record | 37,936 → 25,910 | 4,178,940 → 2,893,820 | 5,499 → 3,963 | 10 → 2 |
| Outgoing records using `.at()` | 39,670 → 27,638 | 4,389,100 → 3,231,980 | 4,934 → 3,398 | 259 → 2,051 |
| Dispatcher, totals | 68,849 → 56,817 | 7,476,440 → 6,191,320 | 7,567 → 6,031 | 8 → 8 |
| Dispatcher, outgoing | 76,160 → 64,128 | 8,251,950 → 7,094,830 | 7,119 → 5,583 | 260 → 2,052 |
| Dispatcher, empty first record | 190 → 191 | 90,060 → 85,040 | 8 → 9 | 81 → 39 |
| 16 single-word fields with sentinel data | 219 → 116 | 22,920 → 11,740 | 16 → 2 | 1 → 1 |

The same-build AAAA and both ABBA runs were identical per revision.
Among 82 cases, 48 improve steps and checks, 11 empty cases increase
both, and 23 are unchanged. Gas decreases in 59 and never rises. Holes
decrease in 26 and increase in four. Besides outgoing records, increases
are 3 → 10 for the first local record and 7 → 9 for a tuple probe.
The three-entry-point class shrinks from 765 to 687 serialized Sierra words
and 1,662 to 1,396 CASM words. ABI and external selectors match.
Each dispatcher test continues to issue exactly one LibraryCall.

### Correctness checks

* `Window.lean` proves the fixed-prefix equivalence with arbitrary
  starts, hidden prefixes, too-short and longer inputs, continuation
  and cell boundaries. The Cairo field lemmas handle negative
  differences modulo the prime.
* `Replay.lean` decodes actual retained machine words into a limited
  symbolic evaluator. Its input length is a variable measured in cells.
  Every hint branch is chosen independently, including the incorrect
  guesses. The evaluator verifies stack and range-check accesses, read
  offsets, option selector, payload order, failure padding and returned
  pointer. It rejects unrecognized instructions, missing values or
  inconsistent writes.
* `Bridge.lean` proves for arbitrary count and positive width that the
  resulting symbolic guards admit exactly the same success result and
  the same aggregate failure result. This assumes valid typed arrays
  whose cell counts and requested cut are below 2^128. Each possible
  source miss is characterized by its exact element count, while the
  grouped miss accepts exactly the shorter arrays.
* `validate.py` instantiates 31 path checks from the four real emitted
  readers on both releases. Together with 28 generic lemmas these
  compile with Lean's kernel and warnings as errors. Every instruction
  and hint of the readers and the additional trial module is also
  independently reassembled. Mutating any of 1,053 individual words or
  31 hint records is rejected.
* The four-field option-returning reader emits exactly the same words
  as explicit `multi_pop_front::<4>()`. A hand-written four-pop sequence
  and the ordinary panic helpers retain their own code. Denying each
  of multi-pop, unbox, struct deconstruction and box forwarding
  separately restores baseline named Sierra. The capture cross-checks
  the sidecar's named Sierra with the CLI and feeds the CLI's raw Sierra
  to both assemblers. Raw numeric IDs may differ between compiler APIs.
* These proofs concern the stated source model and captured methods.
  The optimizer implementation, whole VM and API dispatch remain
  outside this formal boundary. The tests check exact surviving
  assertions and panic payloads with sufficient gas. Available gas or
  out-of-gas thresholds may change with a program's cost.

### Reproduction

The 119 lowering tests, workspace formatting and lowering clippy passed.
Separate ABBA comparisons on 59 unmodified language cases, 87 Starknet
tests and 738 active corelib tests left every tracked counter unchanged.
Three pre-existing print tests remain ignored. These unchanged inputs
are regression checks, not evidence of the pattern's prevalence.

Run `python3 rounds/windows/review.py` for receipt checks, corruption
testing and kernel replay. With the two pinned releases under
`workspace/elisionrun`, `--rebuild --focus` additionally relinks
the sidecars and independently reruns both focused VM arms. Use
new output paths to regenerate. Local archive and binary hashes can
change with build paths or toolchains.

```sh
# In each pinned checkout, frameproof and windows
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/windows/score.py frameproof windows rounds/windows/results.json
python3 rounds/windows/capture_windows.py frameproof rounds/windows/emitted-A.json
python3 rounds/windows/capture_windows.py windows rounds/windows/emitted-B.json
python3 rounds/language/examples.py rounds/windows/language.json --application \
  --baseline elisionrun/frameproof --candidate elisionrun/windows
python3 rounds/flow/core.py rounds/windows/core.json \
  --baseline elisionrun/frameproof --candidate elisionrun/windows
python3 rounds/windows/review.py --rebuild --focus
```
