# Scalar forwarding through temporary arrays

Before pilot. Baseline compiler and corelib 3dd0ecd12dd613045186f35d45422b6ce1439d0e,
workspace/elisionrun/castpaths. Hypothesis: local, fixed, copyable data assembled
into a temporary collection still incurs verification to recover its elements.
Exact provenance and immutable snapshot lengths should let us obtain typed values
directly. Preserve escaping collections, partially consumed spans, malformed
decoder outcomes, panic payloads, custom receivers, field aliases and unused
intervening effects. Avoid public wire, dependency, corelib and runtime changes.
No new target operation without a capability check.

Qualify with exact paired release A/A and A/B/B/A resources including serialization,
fixed data and ABI examples. Preserve counterexamples, neutral and negative outcomes.
Audit emitted Sierra/CASM sizes, independent models, Lean obligations, core suite
plus existing application and language cases. No proving or network fee claims.

## Result

Compiler-only revision 9c2251d537405dc5cce7ae70f41121122879090a removes
redundant local loads and checks. It retains the wire representation where
callers consume it. The code has no dependency on particular codec names.

| Release test, including setup and assertions | VM steps | Estimated gas | Range checks | Memory holes |
|---|---:|---:|---:|---:|
| 256 six-word positions, serialize, import, compare | 47,477 → 26,997 | 5,188,210 → 2,753,650 | 3,844 → 772 | 1,282 → 2 |
| 256 compact readings through the same pattern | 24,179 → 19,315 | 2,707,370 → 2,039,210 | 2,052 → 1,540 | 1,026 → 2 |
| Wallet builds and checks 256 account Calls | 24,324 → 13,828 | 2,826,040 → 1,420,600 | 1,805 → 525 | 1,287 → 7 |
| Wallet via generated Starknet library dispatcher, 256 transfers | 81,886 → 71,390 | 9,159,730 → 7,754,290 | 7,213 → 5,933 | 2,311 → 1,031 |
| Same dispatcher, one transfer | 1,051 → 1,010 | 234,730 → 229,240 | 73 → 68 | 19 → 14 |
| Externally supplied Calls via dispatcher | 1,021 → 1,021 | 357,950 → 357,950 | 84 → 84 | 39 → 39 |

These wallet fixtures exercise transfer-shaped calldata and a local policy, with
actual Cairo account Call values, generated trait dispatch and two library
syscalls on the nonempty success path. They execute no token movement or
storage mutation. The class shrinks from 681 to 673 Sierra words and 1,342
to 1,319 CASM words with identical ABI and entry selectors. An unknown external
Call still runs the original validation.

On Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, one Rayon thread.
AAAA controls then ABBA twice, 109 focused tests per arm occurrence. All repeats
per arm matched exactly. 82 lower steps and estimated gas, 18 lower holes, 16
lower range checks, no increases. Includes all 16 four-pop front/back sequences
at lengths 0, 1, 3, 4 and 6, plus escaping and aliased snapshots, dynamic
positions, different merged lengths, malformed inputs, custom readers, panic
payloads and evaluation of unused values.

ABBA on unchanged suites improved steps and estimated gas on 11 of 738 active
core tests and 11 of 87 Starknet application tests, with unchanged counters on
the 59 language cases. Two core tests also used fewer holes. No increases or
syscall changes. Three already ignored print tests remained ignored. Examples
include core span operations (22 → 4 steps), point Serde for both standard
curves (114 → 83 each), dispatcher Serde (113 → 82), valid wrapper input
(66 → 48) and malformed wrapper input with trailing values (32 → 19).
These are VM resources for individual tests. Neither gas reads under all possible
budgets nor exact out-of-gas boundaries were qualified.

## Why the changes work together

1. Inline at most one small, nonrecursive reader for an exactly constructed
   local span at default inlining. Search the preceding 64 statements for
   1–12 appends. Require a matching chain of scalar reads and at most 48
   blocks and 96 statements. Use the existing inliner mapper for the entire
   callee, including all partial failures and cursor outputs.
2. Allow typed-to-field witnesses from dominating SSA producers to discharge
   repeated conversions after a reader crosses basic blocks. This part stays
   independent of the array optimization.
3. Once existing forwarding makes read results redundant, use exact lengths
   and constant indices to identify the live arm of an array access.
   Only single-predecessor continuations and droppable inputs and outputs
   qualify. Count uses backwards. A pop cannot disappear while a retained
   read or escape consumes its residual cursor. Normal dead-code elimination
   removes any unused array construction. No custom comparator or decoder
   is assumed pure. Disabling the cursor-pop target capability restores
   array operations. The program's own operations remain available.

The unpinned experiments in pilots.json are exploratory. Static read removal
alone improved seven core tests but left the 256-position import at 47,477
steps. The first inlining attempt found no usable metadata at that stage and
the wallet stayed at 24,324 steps. Exposing a complete local reader brought the
import down to 30,837 steps. A checked class-hash conversion still survived in
the Payment example. Cross-block witnesses removed it and brought the import
down to 26,997 steps. Only the final paired revision supports the table.

## Assurance and replay

Reads.lean proves the length prediction and observable hit sequence for
arbitrary lists and operation traces, stability of old indices after append,
and the backward use-count criterion. It models a continuation insensitive to
dead outputs. The preceding round's Casts.lean checks the mathematical cast
obligations. The models leave the Rust passes, inliner, dominance computation
and full VM outside the proof boundary.

Eight functions in projection.cairo go from 648 to 44 total CASM words. An
independent restricted replay permits only input-cell pushes, zero pushes and
returns, using each declared input width, tag, padding and payload order.
It checks all printed byte offsets and rejects 178 single ±1 operand or offset
mutations. It relies on the declared ABI and the compiler disassembly. Both
raw and named compilations are hashed. The rollback driver links against the
same libraries as the release compiler harness.

Compiler tests passed, including all 109 lowering tests, four array-read
snapshots, rust_fmt and clippy for cairo-lang-lowering. Run these from the
challenge root, with the pinned release builds in workspace/elisionrun/castpaths
and workspace/elisionrun/arrayproof for the rebuild and repeat commands.

```sh
python3 rounds/arrayproof/review.py
python3 rounds/arrayproof/review.py --rebuild
python3 rounds/arrayproof/run.py /tmp/arrayproof-fresh.json
python3 rounds/flow/core.py /tmp/arrayproof-core.json --baseline elisionrun/castpaths --candidate elisionrun/arrayproof
python3 rounds/language/examples.py /tmp/arrayproof-language.json --application --baseline elisionrun/castpaths --candidate elisionrun/arrayproof
```
