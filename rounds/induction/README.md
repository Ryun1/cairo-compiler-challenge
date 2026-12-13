# Local bounds on changing loop arguments

Before measurement, use dbac1baf76208a1f0be083f61570b9215d7bce1a
(perf/class-dependencies) as the baseline. Hypothesis for cairo-lang-lowering
is that a constant unsigned loop test can double as a typed witness for the
current iteration. Reuse the witness to eliminate an additional range check
on the update or on arithmetic in the body. Target fewer range checks and
lower runner gas with existing Sierra and VM instructions.

Require a canonical unsigned operation, dead difference results, exact bound
and an unambiguous branch. A back edge, the other arm or a later join must
never inherit the successful witness without a fresh proof. Preserve the
exit comparison, checked overflow, ordered effects, original arguments and
return values. Test empty, boundary and overflowing cases, including near
the maximum, and real compiler output. Risks include more jumps, holes,
new type declarations and changed gas even when the arithmetic is unchanged.
Check a Lean model and compare interleaved A/A and repeated ABBA test runner
measurements separately from corelib, Starknet, signature and class checks.

## Results

Candidate `bc16facae69897cb00174267595f7438002f4152` on perf/induction.
Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0.
Runner counters include assertions and harnesses. Gas is estimated.
The focused A/A control was stable and agreed with both baseline runs.
Both ABBA runs for the focused and Starknet suites were byte-identical.
The signature comparisons also repeated exactly. Corelib and the classes
each had one ABBA screen. No live network, Scarb, compiler timing or
proving measurement is implied.

| Workload | Steps | Estimated gas | Range checks | Memory holes |
|---|---:|---:|---:|---:|
| 1,000 guarded multiply-accumulates | 25,040 → 17,040 | 2,784,040 → 1,914,040 | 4,002 → 3,002 | 1 → 1 |
| 1,000 countdown iterations | 20,040 → 16,040 | 2,214,040 → 1,814,040 | 3,002 → 3,002 | 1 → 1 |
| Immediate accumulator overflow | 59 → 51 | 6,080 → 6,180 | 4 → 3 | 1 → 1 |
| Four guarded byte casts | 72 → 56 | 8,660 → 5,980 | 6 → 4 | 7 → 1 |
| Corelib base 36 conversion | 2,424 → 2,346 | 263,880 → 255,880 | 254 → 244 | 311 → 361 |
| SHRiNCS BLAKE2s validation | 420,445 → 417,922 | 56,724,700 → 56,460,600 | 77,047 → 76,833 | 13,287 → 13,328 |
| SHRiNCS SHA-256 validation | 2,338,791 → 2,336,258 | 4,224,929,945 → 4,224,664,845 | 379,216 → 379,002 | 21,928 → 21,969 |

The forward loop saved eight steps and one range check per iteration
at lengths 0, 1, 2, 64, 256 and 1,000. The reverse loop saved four steps.
The 18 focused tests cover the u128 ceiling, exact thresholds, live values
on a join, append order and three expected panic payloads. 15 used fewer
steps and 14 used less gas. The immediate panic is a real regression.
In [the emitted walk program](translation.json), the loop withdrawal
decreases by 870 but the old failing addition path refunded 970 at PC 98.
The new path returns without that credit at PC 70. A cost model needs to
account for both paths.

Four of 738 active corelib tests changed (three previous skips), all with
lower steps, gas and range checks but 35–50 more holes. The common digit
conversion in corelib/src/to_byte_array.cairo illustrates how alignment
can offset savings. In the standalone [probe](digit.cairo), the successful
low digit path skips 2+9 cells at PCs 61 and 77 [before](digit-policy.casm)
and 15 at PC 10 [after](digit-induction.casm). The high branch still checks
subtraction. This isolates a mechanism, without attributing every extra
hole to this function. A next experiment can use bounded_int_constrain
to expose both intervals, then evaluate both branches together.

22 of 37 signature cases used less gas and fewer steps. 20 added 12–90
holes each. Each SHRiNCS account dropped 984 bytecode words (2.52% BLAKE2s,
2.53% SHA-256). Both compiled hashes changed. All seven classes retained
ABI, selectors and compiler compatibility. The five other compiled classes
were unchanged, as were all 87 Starknet execution tests. No syscall counts
changed. [External builtin declarations](entries.json) still match the
[earlier inspection](../builtins/README.md) at all 43 entries. The ERC20
transfer test used the Pedersen builtin twice on each compiler.

## Assurance and scope

The existing subtraction must have two unused results. The underflow
edge of x < k proves [0,k−1], and the underflow edge of k < x proves
[k+1,max]. Check the boundary, unique incoming edge and dominance before
making a witness available. Replace the comparison only when a rewritten
statement uses the witness. Keep the original wide input. A unit update
uses an existing trim and requires containment in its successful range.
Recompute evidence for each changing loop input. Arbitrary loop invariants
and bounds depending on another runtime variable remain open.

[Guard.lean](Guard.lean) proves the range-check equations select exactly
the right edge for arbitrary field witnesses, proves the hint correct,
and establishes soundness and completeness for guarded unit updates.
Induction preserves outcomes with a common body and source iteration
budget. [translate.py](translate.py) matches all instructions, hints,
return cells and offsets of three actual CASM programs to two manually
interpreted templates. Six mutations must fail template equality. The
template interpretation, compiler's SSA and dominance analyses, full
loop body, gas exhaustion and VM semantics remain outside these proofs.

## Reproduction

Use clean release worktrees workspace/policy and workspace/induction
at the revisions above, workspace/base at the challenge pin and the
local Jezero snapshot specified in rounds/flow/signature.py. From the
challenge root, review the retained results and optionally regenerate.

```sh
set -eu
python3 -m unittest discover -s tests
python3 rounds/induction/review.py
out=$(mktemp -d "$PWD/results/induction.XXXXXX")
for tree in policy induction; do
    for driver in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
    done
    (cd workspace/$tree
     target/release/cairo-compile -s ../../rounds/induction/digit.cairo "$out/digit-$tree.sierra"
     PRINT_CASM_BYTECODE_OFFSETS=1 target/release/sierra-compile "$out/digit-$tree.sierra" "$out/digit-$tree.casm")
done
python3 rounds/induction/bench.py "$out/control.json" --candidate policy
for pass in one two; do
    python3 rounds/induction/bench.py "$out/$pass.json" --application
    python3 rounds/flow/signature.py "$out/sig-$pass.json" --baseline policy --candidate induction
done
python3 rounds/flow/core.py "$out/core.json" --baseline policy --candidate induction
python3 rounds/global/compile.py "$out/classes.json" --baseline policy --candidate induction
python3 rounds/induction/translate.py "$out/translation.json"
python3 rounds/induction/entries.py "$out/entries.json"
```

Formatting, Clippy, 329 compiler release tests and 22 challenge tests passed.
The local patch results/induction.mbox with SHA-256
`c33cfe92ef6000e6bae47bcd8c1cf9b094df3526f71c49ca4bb7705ea82986a7`
replayed on a clean clone and matched tree
`c9d9ea4392b15613a5655b183aa3bc6bed9d30e0`. Roll back with the
baseline compiler and its matching artifacts.
