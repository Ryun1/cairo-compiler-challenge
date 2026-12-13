# Omit singleton intersections at equality joins

**Before implementation and measurement.** Take the latest independently
accepted forwarding candidate as control, either the terminal-return
optimization in workspace/terminal or e44d7789d if that candidate is not
retained. Keep workspace/singletons separate.

A join sees both parent-map key sets before scanning relation variables.
Any variable first observed in the remaining scan must be its own root
on both sides. It may join a pre-existing group (v,v), in which case
it must affect membership and the minimum representative exactly as
before. Otherwise no later distinct variable can join its new group,
and it must be a permanent singleton. Avoid materializing those groups
and vectors. Use their exact membership to synthesize only the missing
identity pairs, in order after existing entries for the same left root.
Preserve the parent map, placeholder order, intersection vectors, all
query answers, diagnostics, and resulting lowered and emitted programs.
Exercise the case where one left root already has a different right root,
the identity already exists as a group, repeated references, and roots
never visited in the second scan. No lookup may invent an identity for
a root mentioned only as a parent target.

Require an independent full ordered comparison against the original join
in Rust tests and model the above reasoning in Lean. Check release
traffic, fresh CLI CPU, wall and RSS, edit controls, diagnostics, original
Starknet and core counters and retain adverse results.

## Model and implementation

Use 7a0401814 in workspace/terminal as the direct base for this
experiment. The bitset starts empty for a join. Visit all variables
with a parent in either input first. Group those exactly as before,
then process variables mentioned by forward relations. Every unmarked
variable at this point is a root in both forests. If its diagonal pair
already has a group, append the variable before choosing the minimum,
even when the other members are aliases. Otherwise record it in a
reusable vector of implicit singleton IDs. Clear bits for every explicit
group member while installing its parents. A remaining mark now means
exactly one final identity pair for that left root. Emit that pair only
after the explicit vector. Drain the implicit vector and clear its bits
when the join is complete.

Singletons.lean proves the claim about late roots, the ordered member
list of existing groups, the exact one-element member list of each new
group, and preservation of the order of lookup results. The combined
query theorem uses the first-occurrence list after filtering duplicates.
Its assumptions include complete parent-key coverage, exact seen marks,
one arena of variable IDs, an ordered prior group list and the minimum of
a singleton. The code's reference meet instead scans all entries, even
duplicates and reverse references. Compare every ordered parent map,
full reconstructed ordered intersection map and each individual lookup.

The constructed join test varies both single-parent links over four
variables, including identities, and independently varies the subset
of variables mentioned by relations. It compares all 4,096 combinations
and checks the scratch state is empty after every join.

## Whole-compiler allocation control (registered after the CLI timing)

The large-input CPU and RSS measurements below were promising while
the stand-alone forwarding replay on PostBaseline showed no change
on those cases. That replay is later than both standard invocations
of forwarding. As a follow-up check before interpreting the timing
result, use the same allocator wrapped around project setup and
compile_prepared_db_program, ending before Sierra serialization.
Prefer a full request count reduction at both large workloads before
attributing their speedup to avoiding singleton materialization. Check
Sierra equality and retain adverse results. Neither measurement covers
retained heap bytes.

## Release results

c840735f2b1d6b4fae4e3cc8208b0465ed76a32e on 7a0401814.
Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread.
Other jobs active. Five ABBA cycles give ten observations for each
arm per row. Show medians and the number of cycles in which the
candidate's pair mean is lower. CPU includes user and system time.
Peak RSS is a process-level measure. Wall time is especially sensitive
to contention. Starknet includes compilation and running all 87 tests.

| Input | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| language | 660.76 → 669.77 (+1.36%, 1/5) | 272.98 → 272.97 (-0.01%, 2/5) | 674.77 → 706.94 (+4.77%, 2/5) |
| decode_16 | 610.71 → 600.46 (-1.68%, 3/5) | 265.42 → 264.73 (-0.26%, 4/5) | 640.93 → 626.11 (-2.31%, 3/5) |
| decode_64 | 707.90 → 703.39 (-0.64%, 3/5) | 324.70 → 320.12 (-1.41%, 5/5) | 763.73 → 730.74 (-4.32%, 5/5) |
| decode_256 | 1939.87 → 1753.88 (-9.59%, 5/5) | 1056.10 → 976.37 (-7.55%, 5/5) | 2304.67 → 2057.44 (-10.73%, 5/5) |
| accrue_16 | 578.04 → 573.31 (-0.82%, 2/5) | 260.68 → 260.61 (-0.03%, 1/5) | 646.27 → 638.07 (-1.27%, 3/5) |
| accrue_64 | 634.29 → 616.50 (-2.80%, 4/5) | 294.01 → 292.55 (-0.50%, 3/5) | 681.12 → 675.76 (-0.79%, 4/5) |
| accrue_256 | 1148.01 → 1050.85 (-8.46%, 5/5) | 682.84 → 657.62 (-3.69%, 5/5) | 1303.13 → 1194.82 (-8.31%, 4/5) |
| starknet | 10843.68 → 10752.19 (-0.84%, 4/5) | 1908.20 → 1898.69 (-0.50%, 4/5) | 16049.92 → 15764.03 (-1.78%, 2/5) |

At 256 inputs both processes use less CPU and memory in all five
cycles. The language case is slightly slower. The full Starknet suite
remains within one percent on CPU and RSS. This is a specialized scaling
gain on large functions, with no broad speedup established.

The snapshot driver reproduced the same class, ABI and CASM as a
fresh compiler across all 60 states. With the first cold state per
process excluded, the median of five cycle medians rose 127.83 →
145.95 ms, with only two cycles favoring B. Peak RSS went from 775.23
to 775.49 MiB. The timing spread was high, with per-cycle medians
between 101.55 and 184.62 ms. Keep this adverse latency result.

## Allocator evidence

ABBA with two captures per arm. Each instrumented driver uses System
and counts requested bytes including positive growth on reallocations.
Neither driver enters the timed CLI. First run the
[unchanged forwarding pass driver](../relationindex/traffic.rs).
It takes a PostBaseline snapshot of each emitted body, reorders its
statements and runs forwarding once on a clone for warmup followed by
the measured replay. This input differs from the arguments used by the
two forwarding invocations inside baseline_optimization_strategy.

| Input | Bodies | Calls | Requested bytes |
| --- | ---: | ---: | ---: |
| language | 50 | 7,388 → 7,123 (-3.59%) | 779,613 → 731,029 (-6.23%) |
| decode_16 | 1 | 1,206 → 1,206 (+0.00%) | 150,204 → 150,204 (+0.00%) |
| decode_64 | 1 | 4,578 → 4,578 (+0.00%) | 593,964 → 593,964 (+0.00%) |
| decode_256 | 1 | 18,030 → 18,030 (+0.00%) | 2,368,860 → 2,368,860 (+0.00%) |
| accrue_16 | 6 | 1,182 → 1,182 (+0.00%) | 154,516 → 154,516 (+0.00%) |
| accrue_64 | 6 | 3,878 → 3,878 (+0.00%) | 579,540 → 579,540 (+0.00%) |
| accrue_256 | 6 | 14,638 → 14,638 (+0.00%) | 2,279,540 → 2,279,540 (+0.00%) |

The separate whole compiler sidecar counts setup and compilation
before serialization, using the same release dependency graph and
allocator observer. It checked raw Sierra digests across all four
runs per input.

| Input | Calls | Requested bytes |
| --- | ---: | ---: |
| language | 3,788,999 → 3,782,564 (-0.17%) | 451,796,767 → 450,447,533 (-0.30%) |
| decode_16 | 3,325,785 → 3,315,855 (-0.30%) | 408,834,318 → 405,673,360 (-0.77%) |
| decode_64 | 4,249,362 → 4,106,617 (-3.36%) | 721,908,886 → 672,369,956 (-6.86%) |
| decode_256 | 16,221,984 → 14,022,613 (-13.56%) | 5,320,619,177 → 4,526,118,943 (-14.93%) |
| accrue_16 | 3,268,417 → 3,260,512 (-0.24%) | 392,813,685 → 390,655,495 (-0.55%) |
| accrue_64 | 3,809,847 → 3,700,388 (-2.87%) | 538,541,251 → 502,735,965 (-6.65%) |
| accrue_256 | 10,567,766 → 8,933,846 (-15.46%) | 2,636,902,458 → 2,059,148,292 (-21.91%) |

For 256 decoded fields, eliminating explicit singletons saves roughly
795 MB of aggregate requests across the full compilation. For 256
accruals it saves 578 MB. This confirms that replaying the pass solely
on the final PostBaseline graph can miss the compiler's cost. The
effect grows with join size in these families.

## Reproduction

Local checks on the candidate were `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked -p cairo-lang-lowering --lib`
(109 passed). A detached git am replay reproduced tree
e2f01057444dba331d51539dc98ec95e8446ecc5.

Use Lean 4.36.0 and `python3 validate.py` plus `python3 whole.py`
to check the receipts. Add `--retrace` to the first command to
replay the seven forwarding traces with the pinned binaries. For a
fresh Darwin comparison use the listed revisions in workspace/terminal
and workspace/singletons. In each, set
`OPENSSL_DIR=/opt/homebrew/opt/openssl@3` and run
`CARGO_BUILD_JOBS=2 cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
Keep the release dependencies for linking the edit and allocation
drivers. Use `python3 validate.py --run /fresh/path` and
`python3 whole.py /fresh/path/whole.json` here.

All 738 active corelib and 87 Starknet resource vectors matched.
Three corelib tests stayed ignored. All seven explicit forwarding traces
matched the committed reference. Ten diagnostic fixtures in the default
and avoid-inlining modes agreed byte for byte on status, stdout, stderr
and any Sierra emitted before source-path normalization.
