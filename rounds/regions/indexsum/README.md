# Checked induction bounds on an indexed unsigned reduction

Before measurement, use workspace/commerce at
dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91 as the control against
workspace/indexsum. Target a default-backend reduction of loop costs
for ordinary indexed array traversals. A zero-based checked u32 index
incremented by one on every back edge bounds all updates through the
first possible failing increment by 2^32. At most 2^32 charges each
at most 2^32 - 1 fit u64. Test a field representation for such an
accumulator and a single checked exit conversion with existing Sierra
operations. Do not infer an unchecked array length bound from the
static type of array_len.

Require an exact private loop, no skipped counter increments, bounded
per-term values and no observation of intermediate accumulator values.
Preserve source order of reads, failures and effects with sufficient
gas. Reject updates that reset or decrement the index, early continues,
nonzero initial sums and arbitrary wide terms. Keep adverse controls,
empty and short costs, ABI and bytecode changes. Measure release
interleaved ABBA, check Lean obligations and run broad core and
contract suites. No edits to judge, gas model or network behavior.

## Compiler and checks

The pinned control is a detached checkout of the same revision in
workspace/ihold. Candidate 48413c59a55bf31f09b399913b4ed79e47d8f06f
is on perf/index-accumulator. The local results/indexsum.mbox applied
to the same tree 65eb210511e1f81be878971f87d4db716f5b4c5a. Formatting,
scoped Clippy, all 99 release lowering tests and clean patch replay passed.

One shared query checks the original caller, the sole direct back
edge and the post-baseline body. It requires the same checked index,
its exact trim-max plus one recurrence, an unsigned widening with a
mathematical maximum and a closed terminal failure handler. The slot
must start at zero and be read only by the checked addition and the
return tuple. The term must fit even if the counter starts at zero
and the last increment fails. No earlier body checks, array reads,
counter checks or logged side effects are removed. The caller, including
a specialized first iteration, upcasts the argument to felt252. Only
the private recurrence uses that representation. The public return
remains checked by downcast or a u128 split using existing libfuncs.
The private parameter edit and calls share the pre-trimming layout.

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread, release
ABBA. The primary 101-case and additional ten-case A/A controls and
both A/B repeats agreed. Runner counters include test scaffolding.

| Case | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Shared indexed sum, 96 u32 to u64 | 2,527 → 2,151 | 288 → 195 | 272,760 → 228,650 |
| 96 prices × u16 rate | 2,626 → 2,343 | 288 → 194 | 282,660 → 247,780 |
| 96 prices with surcharge | 2,722 → 2,439 | 288 → 194 | 292,260 → 257,380 |
| 96 u64 prices × u32 counts | 3,585 → 3,302 | 383 → 289 | 385,210 → 350,330 |
| Counter overflows after five increments | 143 → 123 | 11 → 6 | 16,240 → 13,890 |
| Cart dispatcher, 256 prices | 20,360 → 19,597 | 2,068 → 1,814 | 2,468,700 → 2,374,620 |
| Cart dispatcher, 96 price and count pairs | 12,729 → 12,446 | 1,362 → 1,268 | 1,656,180 → 1,621,300 |
| One-price cart | 470 → 472 | 28 → 29 | 336,900 → 337,170 |

Across 111 focused cases, 70 used less gas and 12 used more. The
regressions were one- or two-item successes, at most 540 extra gas.
Steps fell on 70 and rose on nine. Range checks fell on 59 and rose
on 12. Holes were unchanged. Empty input, reset, skipped increments,
descending traversals, unknown initial totals, exposed prefix sums
and unbounded u64 × u64 terms kept their original counters. The cart
retained its ABI, four selectors, three local library calls, four
storage reads and three storage writes. Its compiled hash changed.
Bytecode rose from 1,688 to 1,716 words and serialized Sierra from
847 to 852. The empty cart was unchanged. No fee, elapsed-time or
end-to-end prover conclusions follow.

Across 146 application and language tests and 738 active core tests,
only the existing indexed traversal at lengths 8, 32 and 96 changed.
All three improved. The three upstream print tests remained ignored
and seven pinned classes were identical. In the 101-case policy gate,
disabled optimization and skipped folding had unchanged counters.
Pair and Quad each improved just one case. Their grouped recurrences
generally lack the direct single update required here.

## Proof boundary

Index.lean checks the division guard, induction over finite event
sequences, application failures and the exact failing increment for
all admissible starting indices. It includes counterexamples to omitting
the last charge or trusting an arbitrary starting total. Encode.lean
builds all signed words and hint text, including the first-item
specialization and the recursive argument layout. The earlier cast
proof fixes the exit branch under any admissible hints for both
integer widths. Lean checked all nine optimized programs in five
templates, rejected 59 deliberate operand, branch and hint mutations
and checked the mathematical capacity for each input shape. A tenth
u64 × u64 program retained its original bytes. Rebuilding reproduced
all ten assemblies. The basic sum grew from 181 to 191 words, the
two-array product from 230 to 244. The control was 230 on both.

The formal model assumes well-typed terms, a faithful lift from the
reviewed templates, and sufficient resources. It does not verify the
Rust matcher, general VM semantics, gas exhaustion, or the behavior
of arbitrary contracts. Branch and storage observations here are
local execution tests.

## Reproduction

Use the [release setup](../../fusion/README.md) and matching checkouts.
The review needs Lean 4.36.0 and the retained receipts.

```sh
python3 rounds/regions/indexsum/review.py
for tree in ihold indexsum; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-policy "$PWD/rounds/regions/transfers/policy.rs"
done
python3 rounds/regions/indexsum/translation.py --rebuild
out=$(mktemp -d "$PWD/results/indexsum.XXXXXX")
for script in fixtures edges; do
    python3 rounds/regions/indexsum/$script.py "$out/control_$script.json" --baseline ihold --candidate ihold
    for pass in one two; do
        python3 rounds/regions/indexsum/$script.py "$out/${script}_$pass.json" --baseline ihold --candidate indexsum
    done
done
for pass in one two; do
    python3 rounds/language/examples.py "$out/language_$pass.json" --baseline ihold --candidate indexsum --application
done
python3 rounds/regions/indexsum/policy.py "$out/policy.json"
python3 rounds/regions/indexsum/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline ihold --candidate indexsum
python3 rounds/global/compile.py "$out/classes.json" --baseline ihold --candidate indexsum
```
