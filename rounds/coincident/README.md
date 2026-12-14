# Remove a pure decision with coincident continuations

Before measurement. Compare 4c02e13a8e3e4e784dbc555b6646dffab5b1f04a
in workspace/translated with an isolated compiler change in
workspace/coincident. The reverse-add examples in translatedcheck
have two successful branches with identical source observations but
still spend one RC and carry AP padding. Hypothesis: remove the
comparison itself when its decision has no possible effect on values
or behavior. Do not duplicate, skip or reorder operand effects. Ensure
both argument evaluations and every preceding fault remain unchanged.

Start with compiler-known primitive order and equality tests only.
Require proof of the same continuation with the same live variables
on every entering edge. No live difference, visible divergent effect,
unmatched substitution or arbitrary call can be dropped. Keep limits
on analysis effort. Verify negative and positive cases in the compiler,
formalize the decision, check actual emitted instructions and resource
deltas versus the pinned compiler under interleaved runs. Rerun the
previous arithmetic and scheduling validations with the same VM,
preserve adverse results and report application effects separately.
No proof-generation or broad application performance claim.

## Implementation and invariants

Compiler `2f09588f8caef372d0940e761300e14e2f311162` on
`4c02e13a8e3e4e784dbc555b6646dffab5b1f04a`. The new logic is isolated
in `cairo-lang-lowering/src/optimizations/const_folding/order_coincident.rs`.
It runs after the original order pass. A comparison can become redundant
when an inner comparison folds and both outer arms return the same pair.

The matcher compares the two unique forward arms of one known total
core integer primitive. Only equality, unsigned overflowing subtraction
and signed difference qualify. Inputs have the same type and can be
copied and dropped. Every comparison output is unused. The pass never
guesses the value of a live difference.

Each arm may construct at most eight unboxed constants, structures or
enum values. Outputs must have matching types. Literal values and enum
variants must coincide. Free inputs are compared by exact SSA identity.
Only corresponding, already matched constructor outputs can be renamed.
Calls, other statements and nested decisions in either arm block the
rewrite. The exits must return the same ordered list, or jump to one
successor with equal substitutions for every destination. That successor
can use the data and perform observable effects.

The comparison and its arms are inspected in the same graph before
any edge is rewritten. The discarded arm is unreachable because it has
only one predecessor. The original block's statements remain in place,
including operand evaluation and all earlier arithmetic failures. The
pass reorganizes the proposed graph and validates SSA before adopting it.

## Evidence design

`Coincident.lean` models a partial environment for each arm, fresh
SSA bindings, correspondence between paired constructor outputs and
a common continuation. The constructor interpretation is arbitrary
but deterministic. Its shape index includes the exact type, literal or
variant. An arbitrary outcome can include the full observable result
of running the common successor on the same state. The proof assumes
correctly typed, fresh SSA names, all required inputs available on
their own paths and a total choice primitive with dead outputs. It
does not replace checking those conditions in the compiler.

The independent numerical gate reuses all 46,261 observations from
[translatedcheck](../translatedcheck). A matching baseline requires
both the compiled images and the raw VM transcripts to equal the last
candidate. Recheck all 1,870 previously slower branches against their
original costs. Reinterpret the two new sets of numeric Sierra for all
170 arithmetic methods and require Lean equality to their sources.

`observables.cairo` adds real array writes around choices, an array
update that differs between arms, swapped fields, different constants
and variants, a live wrapped subtraction, and two checked operands
that can fail in different orders even when the ultimate selection is
irrelevant. `fees.cairo` returns the complete after-fee quote pairs.
It tests homogeneous, mixed, empty and faulting batches. These additional
examples are checked concretely. Full results include panic data and
array contents read from VM memory.

This gate concerns source-level results at sufficient gas. The cost
of the comparison itself can change the available gas. The formal
model excludes gas exhaustion, relocation behavior, execution traces,
proof costs, and preservation of diagnostic source locations.

## Results

Two compiler samples per arm, in A B B A order, were identical within
each arm. The same held for VM replay in a common baseline runner.
The machine was an Apple M4 Max running macOS 15.3.1, Rust 1.97.1,
Python 3.14.6 and Lean 4.36. The files `programs.json.gz` and
`observations.json.gz` retain both images and full typed outcomes.

The Lean kernel accepted the constructor and decision lemmas with
at most propositional extensionality. The independent interpreter of
numeric Sierra found 970 paths on A and 940 on B over the same 170
arithmetic methods. All 40 distinct source equivalence obligations
passed. The method is described in [translatedcheck](../translatedcheck).
The interpreter and proof generator remain trusted. This result covers
the typed expressions reconstructed from those paths. It provides
no formal guarantee for the word decoder, the compiler's shape matcher
or arbitrary hint choices.

Thirty arithmetic methods shrank by 18 assembled words each. The
remaining 140 retained the same sizes. For i128 both `backadd` and
`backsub` went from 103 to 85 words, `tagged` from 95 to 77. The
conditional on Boolean negation in `backright` remains at 119 words.
The fee and observable modules went from 168 to 149 and 309 to 246
words respectively. The schedule module stayed at 282 words.

All 47,921 pairs matched independent oracles, including 29,095
panics. Of these cases, 4,905 executed fewer steps and 4,869 used
fewer range checks. No case required an extra step or range check.
All 1,870 regressions in the previous round now beat the earlier
172685f8e baseline in steps. Memory holes increased in 4,761 cases,
including 4,299 arithmetic successes. They decreased in 69 cases.
These are counts under the selected input distribution.

On the i128 reverse-add tie at the signed minimum, the previous
candidate's two AP increments of 6 and 1 become a single increment
of 9 at offset 36 from entry. The success path takes 14 steps,
down from 18. Range checks drop from 3 to 2, while holes rise from
9 to 11. The check follows the nonzero comparison path in the assembled
code for that one input and requires agreement with VM step counts.

### After-fee quotes

This targeted loop checks a relation between two quotes both before
and after applying the same fee. It materializes both updated values
on every successful iteration. The last row below appends one
overflowing quote after the mixed 1,024-row prefix.

| Input | VM steps A → B | Range checks A → B | Metered gas A → B | Holes A → B |
| --- | ---: | ---: | ---: | ---: |
| 1,024 tied | 35,869 → 28,701 | 4,097 → 3,073 | 3,883,830 → 3,085,110 | 1,025 → 1 |
| 1,024 lower | 35,869 → 28,701 | 4,097 → 3,073 | 3,873,590 → 3,085,110 | 1 → 1 |
| 1,024 mixed | 35,869 → 28,701 | 4,097 → 3,073 | 3,880,190 → 3,085,110 | 661 → 1 |
| Late fault | 35,892 → 28,724 | 4,099 → 3,075 | 3,882,630 → 3,087,550 | 661 → 1 |

For mixed quotes this is about 20% fewer VM steps, 25% fewer range
checks and 20.5% lower runner gas. These gas figures concern metered
routines in the VM harness. The standalone arithmetic methods have no
gas builtin. The schedule input results were unchanged.

## Reproduce

From the challenge root, the following require only Python and Lean.

```sh
lean -j1 -DwarningAsError=true rounds/coincident/Coincident.lean
python3 rounds/coincident/gate.py prove
python3 rounds/coincident/gate.py check
```

With full release builds of the pinned trees, recapture and compare
against the committed evidence. Prepare the runner only once. Replay
uses the retained images and requires only the prepared runner.

```sh
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/translated --runner-dir workspace/coincidentrun/vm
python3 rounds/coincident/gate.py capture
python3 rounds/coincident/gate.py live --runner-dir workspace/coincidentrun/vm
```

On the compiler branch run the following from its root.

```sh
./scripts/rust_fmt.sh --check
./scripts/clippy.sh --locked -p cairo-lang-lowering
cargo test --locked -p cairo-lang-lowering --lib
cargo build --locked --release -p cairo-compile --bin cairo-compile \
    -p cairo-test --bin cairo-test -p sierra-compile --bin sierra-compile
```

## Broader suites

The release lowering tests passed all 77 cases. The compiler gates
above included formatting, Clippy, the lowering tests and release
builds. Each of the following suites also ran on both `cairo-test`
releases in A B B A order. The memory-hole increases in arithmetic
are visible in this separate execution harness as well.

All 737 active corelib tests passed with the three existing print
tests ignored. Four tests used fewer steps, range checks, holes and
estimated gas. The other 733 had identical counters.

| Corelib test | Steps A → B | Range checks A → B | Estimated gas A → B | Holes A → B |
| --- | ---: | ---: | ---: | ---: |
| test_blake2s | 3,849 → 3,637 | 952 → 930 | 467,648 → 438,048 | 201 → 145 |
| test_blake2s_with_abc | 1,948 → 1,842 | 476 → 465 | 237,290 → 222,490 | 101 → 73 |
| test_blake2s_split_and_guarantees | 4,004 → 3,792 | 958 → 936 | 487,354 → 457,754 | 216 → 160 |
| test_sha256_byte_array | 146,567 → 143,069 | 22,017 → 21,654 | 53,304,330 → 52,815,930 | 62,849 → 61,925 |

Each test includes converting digest words to a u256 via multiply
and add. The full tests save exactly 106 steps and 11 range checks
per digest. These measurements do not isolate hash compression.

In the 1,430 unsigned and 1,437 signed comparison tests, 90 and
115 respectively had fewer steps and range checks but more holes.
The improvements affected reverse credit and debit tests only.
Estimated gas stayed unchanged across both comparison suites.

The separate 1,610-case order-join suite had 930 lower gas estimates,
760 fewer-step outcomes, 680 fewer-range-check outcomes and no
increase in any of these metrics. Holes rose on 55 tests and fell on
675. The gains were on the scalar minimum, maximum, clamp and nested
order decisions. The capped invoice loop was unchanged. Total test
steps fell from 63,576 to 58,926, range checks from 4,512 to 3,832,
estimated gas from 6,854,310 to 6,197,310, and holes from 7,341 to
5,711. These totals weight each generated test equally. All 1,927
cases of the separate order-meet suite had unchanged counters.

The final application campaign passed 59 general language tests and
87 Starknet tests with identical counters. No application-level gain
is claimed from those tests.

```sh
python3 rounds/coincident/broad.py
python3 rounds/coincident/broad.py --capture workspace/coincidentrun/fresh
```

The first command verifies the archived measurements. The second
requires both release trees, uses a fresh destination and runs the
six suites again.
