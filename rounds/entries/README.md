# Forwarding same-key dictionary entries

Hypothesis recorded before implementation on compiler
`983dbfadb7f4f017b8baac9da60b152d067bf3ee`. A write immediately
followed by another get of the exact same key on the resulting linear
Felt252Dict exposes the written value and hands back an equivalent
entry. Removing this pair should save a complete repeated access,
including the corresponding squash constraint. Test the straight-line
form first. Then independently check a branch form that retains the
original finalization on an early exit, including overflow and panic.

Preserve the initial and final value of each key, its presence even
when written back unchanged, ordering of distinct keys, all mutation
and call boundaries, and exact panic payloads. Never choose different
keys or dictionaries. Reject unresolved keys even when equal at runtime,
external or user calls, alternate updates and ambiguous join state.
Check the actual gas refund, including the effect of a deliberately
observable gas test. Separate metering changes from map semantics.

Use release A/A controls and interleaved ABBA samples, unmodified
language, application and core suites, generated dispatchers, backend
rollback, an independent model and emitted-bytecode checks. The target
is a broad compiler optimization that avoids redundant work in normal
map code. Record increases and near-miss failures along with gains.

## Decision and scope

Both optimizations are **off by default**, even with automatic gas
withdrawals disabled. An embedder can explicitly opt into
`Optimizations::with_dictionary_entry_fusion(true)` for an environment
where the user accepts different gas and refund observations. The
normal backend allowlist must still support dictionary entry-get,
entry-finalize and squash. With entry-get denied, the baseline code
and counters return.

| Compiler | Local release checkout under `workspace/elisionrun` | Change |
|---|---|---|
| A, `983dbfadb7f4f017b8baac9da60b152d067bf3ee` | frameproof | Original |
| B, `b19f72e5ec15a79628d860a78d602dd225be31c7` | entries | Straight-line forwarding |
| C, `01d86e41631fd84b0e7dfb0c41f13f5385eef18a` | entryguard | Also cross one checked arithmetic branch |

An entry-get and finalize commit `(key, old, v)`. When reopening the
same linear dictionary with the same SSA key, the old value in that
next row must be `v`. Forward it and reuse the first entry. Commit
`(key, old, w)` once. The stored key remains present, including a zero
value. B permits up to four pure scalar operations after reopening.
C also permits unsigned overflowing add/subtract and bounded integer
trim on the first written value, then up to four pure scalar operations
before reopening on the success path. The original finalize is moved
to the beginning of the other branch, before any potential panic
destructor or squash. Each child must have a single predecessor and
must directly consume the linear dictionary. The pass declines other
calls, mismatched concrete operations, escaping entries, non-copyable or
non-droppable stored values, and independently computed keys.

### Observable counterexample

A repeated key refunds 4,050 gas on squash. The three assertions in
`gas.cairo` check 4,050 after direct and out-of-line updates, and 12,150
after two calls. All three pass on every default build and on rollback.
**All three fail** on B and C with fusion enabled, both with standard
metering and with automatic withdrawals disabled. A program can observe
the refund in a caller after the optimized function returns. A local
test for a gas read inside that function would miss this case. These
failures are retained as required negative evidence in `trials.json`.

The pinned Sierra gas model charges two access steps plus the unique-key
squash price up front, or 5,220 units. The difference between unique
(46 steps, six checks) and repeated (nine steps, one check) squash costs
is refunded. Removing one repeated access thus saves 1,170 nominal gas
before branch balancing or unrelated code changes. See
`crates/cairo-lang-sierra-gas/src/core_libfunc_cost_base.rs` and
`crates/cairo-lang-sierra-to-casm/src/invocations/felt252_dict.rs`.
In the gas-disabled runner, the displayed total uses a sentinel
`2^32-1` minus the refund, or 200,000 minus the refund for the three
fixed-budget tests. The checker records the recovered refund separately.

## Release results

The 32 focused metered cases consist of 10 settlement algorithms,
13 adversarial controls and nine calls through a generated Starknet
dispatcher. All 32 passed under every policy. The two default modes
and all rollback checks matched their baseline. The figures below
show **explicitly enabled** B and C. The samples include setup and
assertions, plus serialization, dispatch and return decoding for the
contract tests. They measure Cairo runner resources on synthetic
workloads. No network fee, wall-time or proof-time estimate follows.

| Workload | A steps | B steps | C steps | A → C gas | A → C range checks |
|---|---:|---:|---:|---:|---:|
| 1,024 point awards | 67,218 | 55,954 | 55,954 | 7,243,940 → 6,045,860 | 7,231 → 6,207 |
| 1,024 checked credits | 71,323 | 71,323 | 60,059 | 7,746,620 → 6,548,540 | 8,255 → 7,231 |
| 128 distinct credits | 16,939 | 16,939 | 15,531 | 2,052,540 → 1,902,780 | 1,927 → 1,799 |
| 1,024 checked credits with readback | 90,155 | 77,867 | 66,603 | 9,906,630 → 7,408,070 | 10,695 → 8,647 |
| 1,120 histogram inputs | 74,218 | 74,218 | 61,898 | 8,087,000 → 6,776,600 | 8,979 → 7,859 |
| Dispatcher, checked credits | 117,996 | 117,996 | 106,732 | 12,765,250 → 11,567,170 | 12,404 → 11,380 |
| Dispatcher, credits with readback | 140,076 | 127,788 | 116,524 | 15,273,580 → 12,775,020 | 15,180 → 13,132 |

Relative to A, C saves steps and checks on 22 of 32 and reduces gas on
23. No tracked resource increased. Memory holes and LibraryCall counts
are unchanged. Class Sierra length is 1,668 → 1,665 → 1,661 and CASM
bytecode is 3,803 → 3,798 → 3,795 words with equal ABI and four
external selectors. No persistent storage is involved. On 23 local tests
with withdrawals disabled, 14 use fewer steps and checks. The total
refund also falls on all 14, by exactly 4,050 per removed access.

The unmodified application and language corpus (87 + 59 tests) and
738 active corelib tests matched the default baseline exactly on
interleaved ABBA and BCCB. Three print tests remain ignored. Explicit
B left every counter unchanged. Explicit C improves only the three
histogram cases at 8, 32 and 96 inputs, by 11 steps, one range check
and 1,170 gas per input. The largest takes 5,454 → 4,398 steps,
689 → 593 range checks and 609,810 → 497,490 gas.

## Assurance

* `Entries.lean` checks 18 obligations for arbitrary surrounding traces,
  forged witnesses, key presence and order, squash projections, fallback
  behavior and the resource calculation. `Replay.lean` adds eight
  arithmetic checks under the Cairo field modulus, including witnesses
  for the success and failure ranges.
* `validate.py` independently reassembles every instruction and hint of
  seven emitted methods on each revision. It generates 33 additional
  kernel-checked symbolic evaluations directly from the captured words,
  including both outcomes of each conditional method. The evaluator
  checks the stack, dictionary pointer and rows, range-check pointer,
  constraints and returned values. It assumes the dictionary's old
  value corresponds to a valid squash witness. The separate trace
  model establishes the row rewrite for that condition.
* All 382 single-word and 74 hint-record corruptions are rejected.
  Structural controls bind named Sierra and capability rollback.
  `guards.cairo` exercises call boundaries, panic order, partial
  mutation, checked endpoints, dictionary alias controls, nullable
  values and dynamically equal keys.
* The proofs cover the stated model and closed emitted probes. They do
  not formalize Rust matching, all Cairo-VM instructions, the squash
  implementation or gas-observing equivalence. The negative gas tests
  demonstrate why universal equivalence would be false.

## Reproduction

Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean
4.36.0 and Python 3.14.6. Other jobs were active on this host. The
focused test order is AAAA plus two each of ABBA, ACCA and BCCB. Every
repeat compares default and enabled policies exactly. The first visit
to each revision adds explicit off, rollback and both gas-disabled
policies, checked against the corresponding unmodified release CLI.

`python3 rounds/entries/review.py` checks the saved observations,
source pins, corruptions and Lean proofs. With all three local release
archives present, `--rebuild --focus` also recompiles the probes and
reruns all focused policies. To regenerate in a fresh challenge copy,
use the compiler worktree names above and new output files. Archive
and binary hashes are local build identifiers and may change with
build paths. Compare the methods, ABI, machine code and counters.

```sh
# In each pinned compiler checkout
cargo build --release --bin cairo-compile --bin cairo-test --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/entries/score.py trials
python3 rounds/entries/score.py suite-AB
python3 rounds/entries/score.py suite-BC
for arm in A B C; do python3 rounds/entries/record.py "$arm"; done
python3 rounds/entries/review.py --rebuild --focus
```
