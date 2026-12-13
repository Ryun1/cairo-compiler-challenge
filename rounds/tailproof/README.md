# Stack-loop translation validation

## Pre-measurement scope

At compiler `3f17988a1`, a direct tail call of a gas-metered traversal
builds a new frame whose only continuation is an identity return. Test
the hypothesis that one-time typed argument storage at entry and linear
typed renames on a back edge can target the metered header directly.
A successful translation should keep each logical argument,
continuation, return field, branch, error path and effect in order.
The proposed savings are repeated frame and return overhead. One-time
entry costs may dominate at short trip counts.

Capture actual Sierra and CASM with gas checks enabled. Require the
same body between corresponding labels except for the stated prologue
and tail transfer. Inspect the release artifacts independently of the
compiler transformation. Stress changed types, redirected back edges,
swapped same-type values, omitted live resources and non-identity
returns. Prove the stack transfer and finite iteration property under
the checked hypotheses. Gas charges may change. Distinguish programs
observing gas or crossing a gas threshold from runs with corresponding
gas decisions and no gas-sensitive application behavior. A formal
equivalence result for this fragment does not cover arbitrary Cairo.
Keep the judge unchanged. Use a separate capture for any different
candidate mechanism.

## Revised mechanism

The compiler owner reports that a per-function copy of initial arguments
can regress short loops. The initial join-free prototype accepted
`iterated`, `streaming`, `prefix`, `signed_change` and a same-type
`last` accumulator in exploratory compilation. This follow-up checks
the new first-iteration mechanism separately. The first body retains
the caller frame. Its tail enters a second copy with a stack layout
identical to the back edge. Require matching typed linear transfers at
both sites, exact duplicated exits, fresh branch labels, and a target
at the second gas withdrawal. Expect higher static word count and no
entry copy. Keep any performance conclusions to the separate benchmark.

## Sealed comparison

The [receipt](receipt.json) covers a single release compiler at
`cf0b47df83f8ba246eb7a599fabd26fdb3973bf5`. A and B explicitly set
`RootDatabase::set_stack_loop_budget` to 0 and 256 respectively. The
budget is a cap on extra Sierra statements per generated arithmetic
loop. It is not a CASM word count. Two A B B A captures on an Apple M4
Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1 and Lean 4.36.0 matched.
The default CLI and explicit zero agree on every program after
bijective Sierra ID renumbering and emit identical CASM text.

| Case | Sierra statements A → B | CASM words A → B | Old withdrawal | First | Later |
| --- | ---: | ---: | ---: | ---: | ---: |
| for loop over u32 | 128 → 183 | 160 → 228 | 1840 | 1640 | 1740 |
| while pop over u32 | 121 → 173 | 160 → 228 | 1840 | 1640 | 1740 |
| Prefix array writes | 139 → 201 | 186 → 268 | 2140 | 1940 | 2040 |
| Prices in u128 | 126 → 180 | 157 → 222 | 1740 | 1540 | 1640 |
| Two u64 accumulators | 137 → 199 | 170 → 244 | 1940 | 1740 | 1840 |

Counts are per complete compiled source. Charges are at the transformed
loop function's metered header only. The byte-array checksum, indexed
loop and felt polynomial controls preserve both normalized Sierra and
every CASM word and hint. The five changed images add 357 words overall.
This code-size cost is relevant to adoption. See the
[separate performance experiment](../tail/README.md) for execution data.

## Checked claims and limits

* [Transfer.lean](Transfer.lean) proves that a sequence of fresh linear
  renames carries the same values as a simultaneous call transfer for
  any value type. A source is consumed, its matching destination holds
  the original value, and unrelated slots are untouched. A relational
  induction proves equality of all finite event and terminal-result
  traces under a common abstract body, including non-deterministic
  witnesses. The abstract body must make corresponding decisions.
* [Checker.lean](Checker.lean) constructs both copies from the original
  Sierra row sequence, recomputes both sets of branch labels and checks
  exact equality with the candidate. It requires a single direct
  recursive call followed by an identity return. It verifies the old
  call and return words, the new relative jump, its precise destination
  at the second gas withdrawal, and the complete AP slice for both
  transfers. Every typed rename occupies zero words. The first transfer
  falls through. The last one jumps back.
* [Meter.lean](Meter.lean) checks all ten words at each of the three
  withdrawals, including the failure destination and adjusted RC and gas
  references. It proves the two exact sets of admissible witnesses
  independently of the hint and checks the suggested choice. Under the
  recorded charges and one normal-exit refund, let n denote the number
  of successful transfers inside this function before its final exit.
  With ordinary integer gas arithmetic, a budget covering all original
  withdrawals also covers the new withdrawals. The normal result has
  the same gas for n = 0 and 100 × (n + 1) more gas for n > 0. This is a
  local calculation under the stated path assumptions. In particular
  the first item of a source loop can be handled outside the measured
  function. A budget of 1640 at the u32 iterator header suffices for its
  new first withdrawal but fails the old one. Gas-limited behavior,
  available-gas observations and code hashes can change.
* [frontend.rs](frontend.rs) and [assemble.rs](assemble.rs) are linked
  by [collect.py](collect.py) with the release artifacts used by the
  compiler CLIs, using Cargo fingerprints. The backend runs the registry,
  metadata and gas checks. [program.py](program.py) resolves all aliases
  and labels and matches every row to its ABI and bytecode interval.
  [checker.py](checker.py) traverses every branch in the affected
  functions, checks live typed operands and rejects overwrites and
  leftover values. It checks gas flow through the transfers, normal
  exit redeposits, panic tags, hint descriptors and the physical
  references of each moved value. These Python and Rust checks, source
  selection, debug bindings and mapping of other operations to opaque
  identities are trusted inputs to the Lean statements.
* [review.py](review.py) instantiates all five pairs with kernel
  reduction and rejects 167 changed obligations. Cases include same-type
  swaps at either transfer, altered resource names, wrong code offsets,
  missing renames, invalid gas constraints and changed refund amounts.
  The theorem concerns the emitted control and transfer fragment under
  a shared body relation. It does not independently verify every
  instruction in the body, the frontend, the general stack machine or
  program equivalence under arbitrary gas budgets.

## Reproduce

The first command uses Python and Lean only. The second additionally
requires the corresponding clean release tree in `workspace/tail`,
the original build artifacts and the recorded host metadata. For
separate host captures use a new destination and compare program
content independently.

```sh
python3 rounds/tailproof/review.py
python3 rounds/tailproof/review.py --rebuild
python3 rounds/tailproof/collect.py workspace/tailproofrun/independent.json
```
