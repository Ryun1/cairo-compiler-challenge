# Avoid charging twice for a deferred expression

Before measurement. In the independent i128 tuple probes the compiler
at 9bf354e35 reused bounded products that previously wrote directly
into their output cells. Duplication forced an extra temporary and
copies. Four equal products took 6 → 7 instructions, and alternating
operand order took 6 → 8. The i16 control benefited from separately
pruning dead casts. Distinguish that gain from profitable reuse.

Try sharing an exact binary computation only once an earlier occurrence
has had its result demanded by a real computation in the same basic
block. Keep prior guards on concrete function and operand identity,
droppable inputs, copyable outputs, and effect classification. Do not
sink checks, move consumers, change return layouts, or carry facts
into successor blocks. Keep the independently useful removal of dead
casts. Measure in both directions against 9bf354e35 and compare with
the previous compiler at af2058f56 on shared inputs. Preserve cases
where a proposed cost gate gives up a profitable reuse.

Before any compiler commit run the prior lateinline workload and all
87 Starknet tests on both trees. Check straight-line return tuples,
nested arithmetic, sibling paths, aliasing, earlier panics and logs.
Use raw Sierra and CASM with an independent interpreter. Consider any
adverse change to another measured path, including spills and bytecode
size. This work is a target cost heuristic. Safety does not depend on
whether the cost prediction proves accurate.

A forward-only pilot misses a later arithmetic user when an earlier
product appears in a log entry. The first pilot also credited dead
consumers. For the next gate, collect *all* surviving bounded binary
consumers in the current block immediately after deletion, then reuse
matching calls whenever either definition's result is in demand. Check
both demand orders, repeated and alternating output slots, and a
discarded difference. Preserving the original observations, including
a log write followed by an error, remains mandatory regardless of cost.
Reject a regression in any measured VM counter or in the independently
counted instruction, range-check and word totals of any probe.

## Decision

Compiler revision 19619d04c4b298e80c08be2f2ed4a0914821d5e2 moves
reuse of bounded binary arithmetic to immediately after dead arithmetic
pruning. It records operands and candidate calls in one traversal per
block. For a repeated concrete call on identical ordered SSA values,
one surviving bounded consumer of either result suffices. The retained
definition dominates all replaced uses. The pass only renames uses and
deletes total calls. No operation is speculated. A constructor, upcast
or copy alone cannot justify materialization. The rule is conservative
and can leave opportunities when a different consumer also forces a
temporary.

The pre-commit workload used the same source, VM, parser and ABBA
order as `lateinline/work.py`, without requiring a clean candidate.
The sealed post-commit run used that driver directly. All 991 workload
and 87 Starknet cases passed per arm, with **identical resource counters**
on both revisions and both repetitions. This change recovers a
specialized compiler regression with no measured gain in that larger
application control.

## Independent word review

A B B A captures reproduce the 100 adverse-study baseline images from
`../exactcheck`, plus 24 additional callers across i16, i32, i64 and
i128. Successful direct i128 paths now match their original count at
af2058f56. All previously observed gains in the spread helpers were
retained.

| Successful i128 call | af2058f56 steps | 9bf354e35 steps | 19619d04c steps |
|---|---:|---:|---:|
| Four repeated products | 6 | 7 | 6 |
| Alternating operand order | 6 | 8 | 6 |
| Sibling return | 7 | 8 | 7 |
| Early panic guard | 9 | 10 | 9 |
| Log then guard | 15 | 16 | 15 |
| Default spread helper caller | 36 | 34 | 34 |

Across 402,504 input pairs the decoder found 59,520 shorter traces and
zero longer ones. 11,248,296 → 11,175,552 instructions. All range-check
traces matched. 40 modules shrank, none grew, 65,810 → 65,758 words in
total. This weights each generated input equally and does not measure
throughput. The interpreter compared results and observed effects
against unbounded source arithmetic, including 67,565 failing paths
and 5,472 failures after logging. Sixteen edited programs were detected.
Lean reduced 80 candidate caller paths, eight candidate helper slices,
112 forced-inline paths and 96 additional paths across both arms.
The restricted word model, trust in the decoder and scope limits of
`../exactcheck` apply. No general proof of compiler soundness, minimum
cost, gas equivalence or resource preservation is claimed.

## Unsuccessful pilots

`pilots.json.gz` retains two unapplied patches from 9bf354e35, both
sets of ABBA VM counters, corresponding pre-commit counters for the
accepted version and standalone logs and sources. The first pilot
credited a consumer before pruning. A discarded difference followed
by returning the same product still required eight words, and two
alternating products required nine. The second pilot waited until
after pruning, recovering seven words in both cases. Both only saw
earlier consumers. At all 96 log probes this gave up two instructions
and 200 gas relative to 9bf354e35. A standalone i16 and i128 log
helper grew from 15 to 17 words in the second pilot. The accepted
version restores 15 and all 96 original counters.

## Reproduce

Apple M4 Max running macOS 15.3.1, Rust 1.97.1, Python 3.14.6, Lean
4.36.0. Commands from the challenge root.

```sh
python3 rounds/reusecost/applications.py
python3 rounds/reusecost/verify_cost.py
python3 rounds/reusecost/verify_cost.py --lean
# With both pinned clean release trees in workspace
python3 rounds/reusecost/verify_cost.py --rebuild
python3 rounds/lateinline/work.py --baseline deadmath --candidate reusecost \
  --application workspace/reusecostrun/new-application.json
```

Compiler gates passed with 36 compiler and 107 lowering tests in
release mode, `./scripts/rust_fmt.sh --check` and
`./scripts/clippy.sh --offline --locked -j 2 -p cairo-lang-lowering -p cairo-lang-compiler`.
