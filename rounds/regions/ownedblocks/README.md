# Reuse statement storage through lowering block reorganization

Before implementation. Standalone compiler branch on c3f906e73
(confluence). The earlier project profiles in ../contracts sample
`reorganize_blocks` as the deepest Cairo frame on 86 application
and 16 staking compilation stacks, out of 2,843 and 1,838 respectively.
The optimization strategy invokes it multiple times. Every kept
statement is currently rebuilt twice. The first pass maps representative
IDs. The second pass renumbers surviving IDs according to first use.
Both construct fresh input and output vectors even for identity mappings.
Expect less compiler allocation traffic and possibly lower compilation
CPU on real projects if existing storage is reused. Keep any impact on
RSS, diagnostics and editor sessions visible.

After the unchanged dataflow analysis, move each uniquely owned block.
For a shared or repeated reconstruction preserve the reference's ability
to duplicate a block. Map statement inputs and outputs in precisely
the original order, retaining every location, operand and metadata
field. Do not collapse the two phases for a goto remapping where
the representative pass may discard entries or merge destinations.
Preserve match arm order, empty arms, unreachable block removal,
merged chain order, implicit and explicit parameters, and first-use
renumbering. Do not change the optimization schedule, inlining,
code generation, tariffs or network behavior.

Use a machine-checked commutation argument and differential results
against the old reconstruction. Require exact IR, ordered remappings
and complete program equality. Measure original release compilation
and allocation requests on whole Starknet and staking projects,
full editor cycles against clean databases, unchanged diagnostics,
original corelib and application resources. Keep unhelpful and adverse
observations and distinguish isolated pass costs from whole-program
results. Evaluate statement movement as an independent follow-up.

## Implementation

c9d332af84748a3cc9db682e60ed48bc54c587d4. A fresh git am replay
on c3f906e73 reproduced tree f1964633ea3902ae13c93b8517c30285d0096375.
The topological analysis, predecessor counts, reachability and
parameter mapping stay unchanged. A retained head starts a chain.
A merged successor has a single incoming goto and no incoming
match. Thus chains from distinct heads cannot share a merged
successor. If the retained order repeats a head, copy instead.
On the unique path take the original block and reuse its storage.
Append later statements in predecessor order. Keep the same
emptiness check before eliminating each intermediate goto.

For every local input, output and match-arm ID, compute its
representative, then number that representative. Both passes
visit in the same order and have disjoint state. Locations and
other metadata remain on the original objects. A surviving
goto must run the full two-step rebuild, since some entries
can disappear or collide before they receive a number.
A larger statement vector can now retain spare capacity after
reorganization. Check whole-process RSS separately.

[Rebuild.lean](Rebuild.lean) verifies equivalence of the two-pass
and interleaved streams for arbitrary stateful representative and
numbering functions, including both final states and arbitrary
common edge operations. It also checks consumption versus borrowing
given a duplicate-free order, and the fallback for repeated heads.
It assumes a valid chain partition and the same variable visitation
order. It does not verify the CFG analysis or Rust semantics.

In test builds the prior implementation independently reconstructs
the same input at every nonempty reorganization. It starts with
cloned maps and an empty arena carrying the same identity. Exact
comparison covers all lowered fields, including IDs and locations.
Goto remappings receive an explicit order check as well.
All 113 lowering library tests passed with these comparisons enabled.

```sh
./scripts/rust_fmt.sh
./scripts/clippy.sh -p cairo-lang-lowering
cargo test --release --locked --lib -p cairo-lang-lowering
```

## Measurement

The isolated [pass client](phases.rs) compiles each real project
using the previous [compiler client](../contracts/client.rs). For
every emitted function with a lowered body it obtains the lowering
before optimizations, after baseline optimizations and at the final
stage. At each it copies the IR and invokes the candidate pass once.
It checks the hashes of the ordered formatted inputs and outputs
across both release graphs as well as raw and canonical Sierra.
Only that extra pass invocation enters the allocation counters.
The test-only reference code is absent from both releases. There
is no substitution for the compiler's own optimization schedule.
Isolated counts cannot be added across stages to derive actual
compiler savings.

The ordinary compilation and allocation clients use the same
build graphs without the extra pass calls or IR formatting.
The embedded compiler timer starts before database construction
and stops after returning Sierra. Whole-process CPU, RSS and wall
include emitting raw and canonical programs. A separate allocation
run counts requests and bytes, including positive realloc growth.
The allocation meter forwards to the system allocator. Totals
over a compilation are distinct from peak live memory.

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread on a shared
machine. All 87 application tests and 738 active corelib tests retained
their full resource vectors. Three print tests stayed ignored. The 20
diagnostic case and mode pairs matched. All timed project runs retained
the original and canonical Sierra hashes, with 862 functions and 129,552
statements for the Starknet suite and 535 functions and 84,417 statements
for staking. Every one of the 60 incremental edit states across the five
seeded sequences agreed with clean compilation on both arms.

One fresh A B B A allocation capture per workload. Counts average
the two observations for each arm. The isolated replay checks identical
input and output hashes of the ordered formatted IR at every stage.

| Project and boundary | Allocation requests | Requested bytes |
|---|---:|---:|
| Starknet compile | 45,125,032 → 41,543,836 (−7.94%) | 6,851,100,399 → 6,615,712,374 (−3.44%) |
| Staking compile | 33,108,374 → 31,460,810 (−4.98%) | 4,260,486,258 → 4,151,386,012 (−2.56%) |
| Starknet isolated before optimization | 157,433 → 46,705 (−70.33%) | 25,748,564 → 20,376,948 (−20.86%) |
| Starknet isolated after baseline | 127,937 → 23,251 (−81.83%) | 21,203,835 → 14,994,299 (−29.28%) |
| Starknet isolated at final | 156,690 → 35,098 (−77.60%) | 28,525,959 → 20,365,399 (−28.61%) |
| Staking isolated before optimization | 78,666 → 24,356 (−69.04%) | 13,534,700 → 10,704,364 (−20.91%) |
| Staking isolated after baseline | 75,839 → 12,597 (−83.39%) | 13,185,573 → 9,303,045 (−29.45%) |
| Staking isolated at final | 92,421 → 18,560 (−79.92%) | 18,342,679 → 13,080,951 (−28.69%) |

The following medians use ten fresh processes per arm across five
A B B A rounds. The count is the number of rounds with a smaller
candidate pair mean.

| Project | Compiler elapsed ms | Total CPU ms | Peak RSS MiB | Total wall ms |
|---|---:|---:|---:|---:|
| Starknet | 8,506 → 8,405 (3/5) | 5,507 → 5,273 (−4.26%, 5/5) | 1,267 → 1,297 (+2.33%, 0/5) | 8,699 → 8,736 (2/5) |
| Staking | 7,466 → 7,411 (3/5) | 4,774 → 4,687 (−1.82%, 4/5) | 1,195 → 1,207 (+0.98%, 1/5) | 7,608 → 7,567 (3/5) |

The better allocation totals did not reduce peak memory. The same
tradeoff appeared in editor RSS, 775.67 → 776.34 MiB, 0/5. For
each editor process take the median of the eleven updates after the
initial load, average the two processes on each arm per seed, then
report the median across seeds. Latency was 77.88 → 79.64 ms,
2/5. CPU and allocation results support this change for fresh builds.
There is no consistent wall-clock or editing improvement.

## Reproduction

From this directory run `python3 evaluate.py` to verify the retained
results and Lean model. For fresh results use clean workspace/confluence
and workspace/ownedblocks checkouts at the two revisions above.
In each run the following command and keep its exact dependency graph.

```sh
OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1 \
  cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

With the challenge's workspace/base checkout present, run
`python3 ../../flow/staking_setup.py` and then
`python3 evaluate.py --run /fresh/output/directory` from this directory.
The client uses Darwin peak RSS units and verifies the compiler drivers
before and after the measurements.
