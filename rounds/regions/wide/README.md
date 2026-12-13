# Collective bounds for full-width u128 additions

Before measuring, compare against arithmetic-regions
19b5e46f3a46d83eeef0b9f83187faa7a3d0ecff. Existing directional casts
cannot represent the sum of multiple full u128 operands. Explore lifting
a closed unsigned addition region to field arithmetic with a terminal
u128s_from_felt252 split. Count leaves with multiplicity to certify that
the mathematical result never reaches the field modulus. Retain all the
SSA closure, effect and identical-failure checks in the narrow pass.
An earlier overflow must still go to the same failure handler before any
observable work and return the same value or panic payload.

Preliminary success-path model. A checked u128 addition uses three steps
and one range check. Each deferred field addition is charged at most two
materializations by the default target. A successful split uses two steps
and one range check. The failure branch can cost eleven steps and three
range checks. Pilot thresholds start at two operations to measure this
tradeoff. Measure costs, including gas padding, before selecting a
conservative candidate. Verify support for the conversions and field
operation explicitly. Protect signed operations, subtraction, live partial
values and unsupported targets. Use the same runner and ABBA methodology
as the previous [region experiment](../README.md). No judge or VM changes.

Also investigate preferring a typed bounded subtotal and one original
checked addition when only one input is full-width and the others are
proven narrow. Expect this to avoid the expensive field split entirely
for mixed-width programs. Verify the subtotal independently and compare
with the field-only pilot if implemented.

## Pilot and selection rule

The field-only pilot at e52370192 passed all 82 cases. On 24 successful
two-addition chains steps fell from 510 to 462 but estimated gas rose
from 83,060 to 91,940. Three additions also cost more gas. The gain
started at four additions on these flat dynamic inputs. Moving all
checks to the end raises the cost of the earliest failure even on long
chains. Use a conservative model on the longest execution including
failure. For n original additions budget 3n+2 steps and n checks.
The field implementation is charged 2n+11 steps and three checks in
the default target, allowing a possible literal load per operation.
Require no increase on either longest-path resource and a strict
reduction in checks on success. This gives a default minimum of nine
additions. Preserve the rejected short pilot cases as measured.

For the candidate, also test a single unrestricted input plus certified
narrow inputs. Remove the unrestricted term once, compute every remaining
subtotal under exact narrow bounds and apply the original checked root
to the unrestricted term and the subtotal. Reject duplicated unrestricted
terms. Use the same plan for subtraction only on the original left spine.
Keep the original direction of subtraction. Exercise repeated pivot uses,
early, middle and late failure, two independent outputs and widened
operands of different types. Expect to win on short mixed chains without
the extra cost of a split. Keep the VM and cost model unchanged.

## Application check

Before measuring, scale the previous order-settlement contract to a
full-width unsigned balance and full-width merchant charge. Carrier
and fee inputs remain narrow. Keep storage and library calls, test the
u128 ceiling and retain a generated calldata array. The ordinary loop
has two unrestricted terms when including the running balance. We
expect the three fee terms to fit a bounded subtotal. Check whether
the planner can make that choice with the running balance also live,
and retain any failed attempt to do so.

## Selecting closed prefixes

The first full-width candidate f6ee2fd67 found no change on the
settlement class. The two unrestricted inputs block the single-subtotal
plan. Keep that receipt and the original program intact. Track the last
closed, profitable typed prefix as each region is scanned, using the
same pending-use condition as for a complete region. If the full-width
operation cannot be rewritten under the preferred target plan, emit
that prefix and leave later checks in place. A partially consumed DAG,
where another leaf of a shared sum is still live, must never be mistaken
for such a cut. Compare to 19b5e46f3 and to f6ee2fd67.

## Results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0.
Release binaries ran with one Rayon thread. These are deterministic
Cairo VM counters and the local test runner's gas estimate. The trials
include test wrappers and assertions. They measure neither elapsed
proof generation nor network fees.

The final compiler is `perf/wide-region-prefix` at
`7c2dd2c336ed0b4dfa0a5d88b72818ed638d8d7f`. The table compares it
directly to 19b5e46f3. All 82 sum and control tests and all 41 partition
tests passed. The same-build controls matched. Two A B B A passes per
suite agreed on every counter. The selected 146-case language and
Starknet suite also ran twice in A B B A order. Its counters and all
seven pinned classes were unchanged. Both candidates matched all counters
on 738 active corelib tests in one A B B A pass each, with three
pre-existing ignored print tests. This isolates an improvement to
ordinary programs using these arithmetic patterns. No improvement was
measured on the pinned ERC20 or signature classes.

| Workload | Steps A → B | Range checks A → B | Estimated gas A → B |
| --- | ---: | ---: | ---: |
| 24 three-input mixed additions | 510 → 462 | 48 → 24 | 83,060 → 71,780 |
| 24 sixteen-input balanced u128 trees | 1,758 → 1,086 | 360 → 24 | 229,700 → 154,340 |
| 24 shared nine-addition DAGs | 1,134 → 750 | 216 → 24 | 157,220 → 120,740 |
| 24 full u128 chains of 31 additions | 3,294 → 1,854 | 744 → 24 | 410,180 → 231,140 |
| 24 mixed chains of 31 additions | 3,294 → 1,854 | 744 → 24 | 410,180 → 210,980 |
| 24 two-output operations | 822 → 726 | 96 → 48 | 117,620 → 104,660 |
| 24 debits with three fees and one u128 amount | 702 → 606 | 96 → 48 | 105,620 → 92,660 |
| 31-addition chain, earliest overflow | 61 → 95 | 1 → 3 | 17,170 → 9,710 |
| 31-addition chain, final overflow | 151 → 95 | 31 → 3 | 17,170 → 9,710 |
| 192 doublings of zero plus one | 599 → 217 | 193 → 2 | 74,510 → 23,780 |
| Exact field alias, checked overflow | 236 → 158 | 69 → 3 | 74,110 → 23,380 |
| 64-payment contract after one initial payment | 9,056 → 8,796 | 991 → 861 | 1,276,140 → 1,241,040 |

The long zero and exact field alias tests are artificial stress cases.
Repeated doubling creates exponentially many expanded leaves in a
linear-size DAG. The input `2^59+17` doubled 192 times plus one is
exactly PRIME. A single unguarded field expression would return zero.
The selected compilation splits the zero path into two checks and still
panics with the exact u128 overflow data for the prime.

The contract includes test dispatch, array construction, calldata,
iteration and storage. Both versions made three library calls, three
reads and two writes in the batch test. The ABI, selectors and final
balances matched, including an exact u128 maximum. Closed prefix
selection reduced compiled bytecode from 754 to 726 words while Sierra
grew from 418 to 449 words. The class passed the existing compatibility
check and its compiled hash changed. The intermediate candidate had
identical artifact and execution counters to the baseline. Each contract
receipt includes a same-build control and two A B B A comparisons.

### Tradeoffs

* Twenty-two of 123 focused tests took extra steps, exclusively on
  failure paths. Six used two extra range checks on early failure.
  Seven grew in memory holes. The balanced tree, for example, went
  from 241 to 313 holes. No focused gas estimate rose under the
  selected policy. Fifteen rose in the retained field-only pilot.
* The cost rule charges local arithmetic, conversions and conservative
  materializations. It does not bound full-program gas padding, memory
  holes, class size or the latency of an early failure. It chooses
  whole typed plans first, whole eligible field plans next and usable
  typed prefixes last. This is a bounded search, with a 256-operation
  limit on each u128 candidate and 64 consecutive unclosed nodes.
* This change adds a public `field_sum` target capability. Callers
  constructing targets from scratch need to set it. Backend allowlists
  must contain all three introduced operations. A bounded subtotal uses
  the existing bounded addition and upcast capabilities independently.
* The remaining unchecked boundary includes compiler recognition of
  typed calls, correctness of the SSA use data, effects, common panic
  continuations and correspondence with the VM implementation. The
  theorem assumes pure, total intervening operations, a shared failure
  behavior and no escaped intermediate results.

## Assurance

`Wide.lean` proves exact mathematical values for every field node from
the bound on expanded leaves. Aggregate use equality implies that all
earlier nodes feed the root. Any earlier overflow forces the terminal
check to fail. The split proof covers arbitrary hinted limbs,
recomposition modulo PRIME, the special maximum-high-limb branch and the
nonzero quotient guard. Separate lemmas cover typed subtotal merging
with at most one unrestricted summand, left-spine subtraction, and the
checked u128 branches. `Guards.lean` composes all three plans with
arbitrary success and failure continuations, checks the high-limb
comparison in the field, and verifies the default cost threshold.

`translation.py` decodes the actual printed add instructions of seven
standalone programs. Lean proves their arithmetic over arbitrary inputs
of the declared widths, checks that all stack references are defined
and compares every line with the templates in `Emit.lean`. The debit
case checks the exact subtotal combined with a final subtraction
template. All 22 deliberately corrupted operand, branch, hint, range
check, result or panic variants failed validation. A fresh rebuild
reproduced the listings and proofs. The templates are reviewed models
of the printed CASM. This is neither an assembler proof nor a theorem
about every compiler output. The settlement contract is evaluated by
differential execution.

### Local commits and replay

| Candidate | Compiler commit | Role |
| --- | --- | --- |
| `pilot` | `e523701921f3642a09362858782cac2e8232ee74` | Rejected field-only threshold |
| `wideregions` | `f6ee2fd67c129ae48ce57025bc1fd74230c54c0f` | Typed and field plans |
| `prefixregions` | `7c2dd2c336ed0b4dfa0a5d88b72818ed638d8d7f` | Selected closed prefixes |

Apply only the last two in order. Patch replay against 19b5e46f3
reproduced trees `85642f4cce8d0d8acabe09538bca9e280f6e4e89`
and `243af177ecc84b5b6d0dd76d78fac63588491285`. The local exports
`results/wideregions.mbox` and `results/prefixregions.mbox` have SHA-256
`2ef6dbdcf6e65aadee5528d340ce3891ffda39e292621c5bcd749de2d401a2d2`
and `52b558eb93d3e1765e96f48ae4ef9f01a4c2db4539c6f4a473f50e9ebc2cdec9`.
Revert in reverse order. Both commits passed the repository formatter,
scoped Clippy and all 94 release lowering tests. Snapshots include
both operand orders, debit, shared unrestricted input, one field split
and a retained final unrestricted check.

### Reproduction

Use clean worktrees at these commits and the release environment of
the [earlier fusion round](../../fusion/README.md). The optional pilot
worktree reproduces the discarded success-only policy. The first
candidate also has one A B B A partition run and two focused runs
before the separate prefix selection change.

```sh
python3 rounds/regions/wide/review.py
python3 rounds/regions/wide/translation.py --rebuild
out=$(mktemp -d "$PWD/results/wide.XXXXXX")
for tree in regions wideregions prefixregions; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-classes classes.rs
done
for script in partitions fixtures; do
    python3 rounds/regions/wide/$script.py "$out/${script}_control.json" --baseline regions --candidate regions
    for tree in wideregions prefixregions; do
        for pass in one two; do
            python3 rounds/regions/wide/$script.py "$out/${script}_${tree}_${pass}.json" --baseline regions --candidate "$tree"
        done
    done
done
for tree in wideregions prefixregions; do
    for pass in one two; do
        python3 rounds/language/examples.py "$out/language_${tree}_${pass}.json" --baseline regions --candidate "$tree" --application
    done
    python3 rounds/flow/core.py "$out/core_${tree}.json" --baseline regions --candidate "$tree"
    python3 rounds/global/compile.py "$out/classes_${tree}.json" --baseline regions --candidate "$tree"
done
python3 rounds/regions/wide/contract.py "$out/orders.json"
python3 rounds/regions/wide/selected.py "$out/selected_orders.json"
python3 rounds/regions/wide/translation.py "$out/translation.json"
```
