# Independent validation of grouped loop metering

## Pre-measurement claim

Compare the same release with `LoopMetering::Single`, `Pair` and `Quad`.
For eligible generated direct-tail functions, expect groups of exactly
one, two and four ordered body invocations for a complete recursive
group. Only a full group can recur. Exits and errors may stop at any
earlier position. Confirm that a new group starts at the normal gas
check. Check exact branch edges, argument substitution, typed transfers,
return layout, effect order and the emitted metering. Include ineligible
controls. Reject incomplete coverage or aliases of live arguments.

The functional claim is conditional on matching non-meter behavior.
Explicit gas, environment observations and insufficient resources can
violate that condition. Establish finite trace and stopping equivalence
for arbitrary shared body behavior when the corresponding metering
events succeed. Account separately for the changed prepayment schedule,
including short trips where the last group stops early. Seek precise
bounds and near-threshold counterexamples. Keep measurement separate
from the main challenge and from runtime performance conclusions.

## Observations at c4c01eb97

The table gives the debit at the **recursive generated function**.
Callers, including any specialized first iteration, have separate costs.
All seven examples took the requested group size. The manually metered,
scalar and ByteSpan controls have identical lowered dumps, Sierra,
CASM, hints and words across all policies. A separate exploratory case
with both a ByteSpan iterator and an unrelated Span argument still
unrolled at this revision. The control only covers the isolated case.

| Function | Single | Pair | Quad |
|---|---:|---:|---:|
| iterated | 1840 | 2810 | 4750 |
| streaming | 1840 | 2810 | 4750 |
| prefix | 2140 | 3210 | 5350 |
| signed_change | 2110 | 3350 | 5830 |
| polynomial | 1570 | 2270 | 3670 |
| stop | 1940 | 3010 | 5150 |
| pair | 1940 | 2910 | 4850 |

Each recursive transfer has zero credit. Given a finite successful
metering trace of N body invocations, including the last body that stops,
the minimum starting budget here is `ceil(N/k) * debit`. That also applies
to a trace ending in an application panic. For instance an empty first
pop in iterated with gas 1840 reaches the normal exit in Single. Pair and
Quad take the gas error. For four invocations ending in the fourth body,
4750 covers Quad, while Pair needs 5620 and Single 7360. The last group's
credit is added **after** admission, so a cheap exit need not have a low
threshold. Credits can exceed this function's debit. These thresholds
are local and assume ordinary integer gas balances with no overflow.

[prices.csv](prices.csv) records every exit, indexed by attempted pop
within the group. Zero denotes refused admission. The two signed overflow
labels distinguish the two Sierra branches. The prices are observations
of emitted code, not a derivation of the compiler's cost model.

## What is checked

* Lean checks a shared event-producing body relation, with no bound on
  finite trace length or group size except positivity of the latter.
  The state may include external memory and the result may be an error.
  `equivalent` handles both directions. `stopped` characterizes the
  prefix before a refused group. `grouped` accounts for arbitrary path
  debits and credits. `minimum` derives the ceiling formula once only the
  final group can earn a credit.
* The read-only driver emits the monomorphized and pre-optimization
  lowering. Python compares all typed paths after gas, panic and
  destructor lowering against repeated Single paths. It checks argument
  substitution, output position, matched branch order, statement order
  and the identity of the panic continuation. It also compares the ABI
  with Sierra type references expanded.
* Python checks ownership and all Sierra edges of the recursive function.
  The CASM projection recomputes AP and PC changes from the words, takes
  both outcomes of every conditional jump, checks the recursive target
  and direct return, and follows straight-line panic builders. It tracks
  the unique gas value through the header, delayed credit, actual stack
  writes, calls and returns. It rejects unknown gas consumers. Lean
  separately matches the ten actual header words per image using
  [the frame-relative encoding](../tailproof/Meter.lean) and proves
  existence and forced choice for every valid starting gas and every
  admissible hint witness. Each grouped image also has checked budgets
  demonstrating both directions of the prepayment difference.
* This trusts the dump and assembly tools, the parsers, ordinary
  well-typed Sierra, Cairo's instruction and range-check semantics,
  and body behavior independent of the metering change. The projection
  leaves non-meter arithmetic uninterpreted. There is no claim of full
  compiler or bytecode equivalence, identical gas observations, identical
  out-of-gas behavior, runtime savings or prover savings.

## Reproduction

Run from the challenge root with Lean 4.36 and Python 3.14.

```sh
python3 rounds/groupcheck/review.py
python3 rounds/groupcheck/review.py --rebuild
```

The first command uses the recorded programs. The second also requires
the pinned clean revision at `workspace/batching` with release
`cairo-compile` and `sierra-compile` and their Cargo artifacts.
The original capture used an Apple M4 Max with 14 logical cores and
Rust 1.97.1. Both captures use 1/2/4/4/2/1 ordering. The ordinary CLI
must reproduce Single after renumbering Sierra IDs, with identical CASM.
All modes must agree with the release backend. The review rebuild
compares complete programs including IDs and debug references. Exact
reproduction may therefore be sensitive to toolchain and interning.

The pinned rebuild matched all 21 changed-policy loop images (including
the seven Single references) and nine control images. The review covered
140 lowered paths, 147 Sierra metering paths and 2,832 projected code words.
It rejected 1,541 individual edits, including a +1 mutation at each of
604 meter, gas-copy, call or return words, swapped same-type tail operands,
changed statements, swapped branches and removed returns. Signed overflow
has two Sierra failure branches for one lowered failure path.
