# Collective u256 additions

Before running, compare `prefixregions` at
7c2dd2c336ed0b4dfa0a5d88b72818ed638d8d7f and `u256regions`.
Explore lowering closed regions of checked u256 additions to one low
sum and one high sum in the field, with a single low-limb split for
the exact carry, followed by a high-limb split and original overflow
semantics. A carry can exceed one for sums of three or more words.
Require canonical exact operations, no escaped intermediate results,
no effects past a delayed failure, identical panic continuations, all
unsigned limbs, and exact no-wrap bounds in the field. A new runtime
operation or a protocol change is out of scope. Benchmark both carry
paths and failures, include real contract dispatch and storage and
compare gas, steps, check demand, class sizes and hash or ABI changes.
Retain unsuccessful attempts. Verify the arithmetic model and inspect
actual CASM as a separate assurance boundary.

### Field-pair pilot

Select regions with at least three checked additions. Recognize the
canonical U256Add implementation and reuse its installed expect
specialization and panic literal. All selected errors must consist
solely of constructing the same error variant and returning it.
Only generated success projection may intervene. Reject partial sums
that escape the proposed region. Measure no carry, full carry, final
failure, first failure and aliasing independently. In a sum of n words
the low carry can reach n-1. Use unbounded integer arithmetic for the
expected result and include input fields at the u256 maximum. Check
whether the threshold also wins on gas, code size and both success
paths before selecting a final policy.

### Adverse controls

Before selecting a policy, check u256 values constructed from narrower
sources, literal sums, precomputed constants, mixed high and low limbs,
shared dynamic inputs, user-defined operators and escaped results.
An earlier runtime check can become redundant after scalarization,
particularly when every high limb is zero. A pre-inlining replacement
must not crowd out cheaper arithmetic in that case. Verify the cap using
a repeated shared expression whose mathematical high sum is PRIME
and whose low sum is zero. Compare against an all-zero input executing
every addition in the same generated program.

### Candidate policy

The retained pilot at fb7389bd9 reduced gas for every changed
dynamic case. Eight evaluations of fifteen additions without low
carry fell from 2,438 to 718 steps. The 64-row payment test fell
from 16,714 to 14,114 steps. The adverse suite also exposed real
counterexamples. An all-constant sum rose from 1,500 to 3,410 estimated
gas and introduced a runtime check. One unrestricted word plus three
words with high halves set to zero rose from 6,110 to 6,420. Skip direct
constant operands and mixed opaque and locally constructed words.
Preserve all-dynamic regions and homogeneous locally constructed
inputs. Model successful no-carry local arithmetic by charging up to
two materializations per lifted add, including the final high carry
addition, and two successful splits. Require this to cost at most the
six steps per input addition needed for the original two limb checks.
Require a strict reduction in checks even for a low-carry success.
Check the actual field order of u256 and the complete panic wrapper
on both exits. Keep the original pre-inlining input fixture unchanged.

## Selected compiler

The candidate is `perf/u256-sum-regions` at
`8f11aed72f9e2945998db26357ec5f3b3d3e99dd`. The discarded pilot
`fb7389bd94cec2e242561b584216792c300a1f57` is a separate branch
from the same baseline. Replay of the candidate patch against 7c2dd2c33
reproduced tree `21efcafd41388b0d19eddfc6feebf9977ab332f0`.
The local `results/u256regions.mbox` has SHA-256
`6dd590720a94123513b6a206ae5c35b4b528ba08bdbdf66b948d59d864043add`.
Revert the single candidate commit to restore the u128-only baseline.
Both versions passed formatting, scoped Clippy and 95 release lowering
tests. The candidate adds snapshots of an intervening failure and a
static sum to the balanced addition snapshot.

### Mechanism and scope

Before inlining, identify the canonical core integer implementation of
`Add<u256>` and the low/high u128 layout. Check the exact wrapper around
`u256_checked_add`, including both forwarded returns, the instantiated
option expectation and its literal. Reuse that expectation and the
original panic edge at the end. A new wrapper shape, additional cleanup,
a nontrivial error handler, an intermediate that escapes the group, or
a disabled field operation blocks the transformation.

Write R for 2^128 and P for the Cairo field prime. Let L and H be the
mathematical sums of the low and high limbs. Split L into qR + r. The
narrow branch supplies q = 0. The wide branch supplies both the full
quotient q and the remainder r. Test H + q using the second split.
A narrow result gives the two limbs r and H + q. A wide result routes
to the original overflow handler.

With w expanded leaves, each limb sum is at most w(R−1). The quotient
is below w and even the adjusted high sum is below wR. Repeated
subexpressions count once for each incoming use. The cap w ≤ 2^122
keeps all field operations below P at every point. The search also
limits a candidate to 256 nodes and 64 consecutive unclosed nodes.
All source nodes contribute nonnegatively to the final checked result,
so any earlier overflow remains an overflow. Only generated success
projections may intervene between the calls.

## Measured outcomes

Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1 and Lean
4.36.0. Release tools used one Rayon thread. Both focused suites ran a
same-build control and two interleaved A B B A comparisons with stable
counters. The application suite ran A B B A twice. The corelib and
seven pinned class comparisons each ran A B B A once. All counts
include test dispatch and assertions. Gas is a local estimate and
carries no claim about fees, proof latency or throughput.

| Workload | VM steps A → B | Range checks A → B | Estimated gas A → B |
| --- | ---: | ---: | ---: |
| Eight four-input sums, no carry | 614 → 334 | 48 → 16 | 77,700 → 55,860 |
| Eight four-input sums, carry three | 662 → 382 | 48 → 32 | 77,700 → 55,860 |
| Eight balanced eight-input sums, no carry | 1,222 → 462 | 112 → 16 | 149,700 → 68,660 |
| Eight balanced eight-input sums, carry seven | 1,334 → 510 | 112 → 32 | 149,700 → 68,660 |
| Eight sixteen-input sums, no carry | 2,438 → 718 | 240 → 16 | 293,700 → 94,260 |
| Eight sixteen-input sums, carry fifteen | 2,678 → 766 | 240 → 32 | 293,700 → 94,260 |
| Eight shared subexpressions, full carry | 814 → 398 | 64 → 32 | 94,100 → 57,460 |
| Sixteen-input sum, earliest overflow | 72 → 108 | 2 → 6 | 36,250 → 11,320 |
| Four inputs widened from small words | 35 → 23 | 2 → 0 | 4,840 → 2,200 |
| 64 payments after opening entry | 16,714 → 14,114 | 1,322 → 1,062 | 2,172,590 → 1,891,790 |
| 64 payments with frequent carries | 17,347 → 14,747 | 1,322 → 1,190 | 2,230,790 → 1,965,990 |

The local settlement contract includes calldata, account balance
updates, three library calls, six storage reads and four storage writes
in each batch. It tests exact balances including the u256 maximum.
The compiler reduced its Sierra size from 682 to 606 words and its
compiled bytecode from 1,406 to 1,277 words. ABI and selectors were
identical and compatibility passed. Its compiled class hash changed.

All 69 focused tests passed. The nine earliest-overflow tests took
additional steps and four extra range checks. Memory holes grew from
97 to 105 on the four-input full-carry case. No focused gas estimate
increased. A 192-doubling shared expression with a mathematical high
sum of P still produced the required overflow. Its all-zero counterpart
executed every addition, with 386 → 4 range checks. These latter cases
are stress tests. No resource counter changed on the 146 language and
Starknet tests or 738 active corelib tests, with three ignored print
tests. All seven pinned classes were unchanged.

### Assurance and limitations

`Word.lean` links arbitrary checked unsigned graphs to both lifted
graphs. It proves per-node value reconstruction, preservation of an
earlier failure, uniqueness of the low split under arbitrary hints,
no field wrap including the carry, the complete result and equality
after resuming the original error or success continuation. It uses
the [earlier split and closure lemmas](../wide/README.md).

`words.rs` links against each compiler's release libraries and assembles
the same Sierra program used by the stand-alone CASM compiler. Their
printed programs must agree. `translation.py` decodes frame and stack
operands directly from the emitted words. `Encode.lean` independently
packs signed offsets, flags and immediates for the complete two-split
template. Lean checks equality against every assembled word, hint
location and hint text, and verifies the decoded arithmetic for arbitrary
valid inputs of each of nine selected programs. The signed words are
the assembler's output before VM field normalization. The separate
`Word.Encode.checked` theorem relates the exact aggregate properties
to the checked source result under the two split specifications.

The balanced eight-input program shrank from 458 to 104 assembled words
and the sixteen-input chain from 954 to 120. All 26 deliberate operand,
instruction, immediate, return, hint or branch corruptions were rejected.
The raw words, source digests and proof receipts are retained. The
Lean templates are reviewed models. The correspondence of the
templates with general Cairo VM instruction execution is outside these
proofs. The compiler relies on corelib's checked-add semantics,
well-typed SSA, correct use counts, and purity of the recognized wrapper.
The contract itself has differential execution evidence only. No
end-to-end prover was run.

## Reproduction

Use the [earlier release setup](../../fusion/README.md) with clean
`workspace/prefixregions` and `workspace/u256regions` worktrees.
The first command checks retained evidence and reruns Lean. The second
requires the release tools and word drivers and checks a fresh rebuild.

```sh
python3 rounds/regions/u256/review.py
for tree in prefixregions u256regions; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-words "$PWD/rounds/regions/u256/words.rs"
done
python3 rounds/regions/u256/translation.py --rebuild
out=$(mktemp -d "$PWD/results/u256.XXXXXX")
for script in fixtures adverse; do
    python3 rounds/regions/u256/$script.py "$out/${script}_control.json" --baseline prefixregions --candidate prefixregions
    for pass in one two; do
        python3 rounds/regions/u256/$script.py "$out/${script}_${pass}.json" --baseline prefixregions --candidate u256regions
    done
done
for pass in one two; do
    python3 rounds/language/examples.py "$out/language_${pass}.json" --baseline prefixregions --candidate u256regions --application
done
python3 rounds/regions/u256/contract.py "$out/orders.json"
python3 rounds/flow/core.py "$out/core.json" --baseline prefixregions --candidate u256regions
python3 rounds/global/compile.py "$out/classes.json" --baseline prefixregions --candidate u256regions
python3 rounds/regions/u256/translation.py "$out/translation.json"
```
