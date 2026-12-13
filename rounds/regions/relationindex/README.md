# Keep one physical copy of every forward relation

**Before implementation and measurement.** Compare 8523b52b6
(workspace/edgeflow) with an isolated candidate in workspace/relationindex.
Since equality analysis already records complete facts as keys of an
append-only ordered map, store reverse entries as stable indices into
that map. Avoid duplicating the relation payload on every insertion and
branch copy. Check overwritten outputs, old representatives, placeholder
IDs, aliasing, collision semantics and merge order independently against
the original full reverse map. Prove that the index recovers the old
observation, including when forward values change. If removing duplicate
merge traversal, show every omitted identifier was necessarily seen and
the first-seen order is unchanged.

Use ../../forwarding/measure_projection.py unchanged. Check emitted
Sierra and all 87 original Starknet counters. Also exercise ordinary
contract edits, dependence changes and overlays against fresh builds via
../../snapshots/client.rs when feasible. Keep CPU, RSS, wall time,
edit latency and execution counters separate. Expect gains mostly for
large branch-heavy functions. Retain adverse results and avoid a blanket
compiler speed claim on this shared Apple M4 Max.

Secondary pre-measurement boundary. Instrument requested allocation
count and bytes in a separate release-linked client calling the public
variable_forwarding pass. Use a clone of each emitted function body
at PostBaseline after reorder_statements, warm the pass once, and
compare ordered input and result dump digests. Count calls to the
allocator and requested growth independent of process RSS, without
timing the instrumented client. This is a repeatable pass-level
experiment, not an estimate of retained memory or the complete build.

## Implementation and independent checks

e44d7789dad1d1a2ab88a55961725afe48ba04b4 stores each reverse fact
as the insertion index of a key in the same state's forward map.
The keys are append-only. Updating the output for a relation preserves
its index. Cloning retains order. A merge builds both maps afresh.
The prior two-step lookup and write becomes one insert_full plus a
value update on collisions. Union operates exclusively on the parent
map, so the provisional output cannot be observed.

A trailing reverse scan is redundant. Every reverse entry cites a
key in the preceding forward scan. Its output is either still there
or has already become a parent-map key. The latter can happen only
when reinserting that relation redirects the prior output to its root.
Parent keys are never deleted. Therefore all references in the old
suffix have already been seen, even when old reverse keys survive.
No merge, group, first occurrence or placeholder ordering changes.

Relations.lean checks slot preservation, the invariant under replacement,
the sparse-parent implication and omission of that suffix for both inputs.
This is a mathematical model. It assumes ordered-map slot semantics,
a missing parent returning the input, and an exact first-seen bitset.
In test builds the Rust implementation keeps an independent full-payload
reverse map and feeds the original longer scan to the reference merge.
Tests compare every reverse lookup and ordered output at observation
points. A focused case exercises rehashing, forked copies, stale keys
and overwritten aliases.

## Fresh CLI processes

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread. Five ABBA
cycles, medians of ten samples per arm, percent change and cycles
with a lower B mean. CPU is child user plus system time and RSS is
peak resident memory. Other jobs were running. Starknet includes
compilation and execution of 87 original application tests.

| Input | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| language | 567.57 → 558.77 (-1.55%, 4/5) | 272.46 → 272.33 (-0.05%, 3/5) | 574.73 → 564.28 (-1.82%, 3/5) |
| decode_16 | 519.28 → 519.13 (-0.03%, 3/5) | 264.70 → 263.23 (-0.55%, 5/5) | 527.21 → 527.60 (+0.07%, 3/5) |
| decode_64 | 618.22 → 608.46 (-1.58%, 4/5) | 336.33 → 322.92 (-3.99%, 5/5) | 622.14 → 620.67 (-0.24%, 3/5) |
| decode_256 | 1676.07 → 1556.67 (-7.12%, 5/5) | 1235.24 → 1071.98 (-13.22%, 5/5) | 1689.39 → 1565.71 (-7.32%, 5/5) |
| accrue_16 | 480.63 → 486.28 (+1.18%, 3/5) | 261.07 → 260.57 (-0.19%, 5/5) | 486.22 → 492.85 (+1.36%, 2/5) |
| accrue_64 | 497.54 → 498.40 (+0.17%, 2/5) | 297.52 → 289.35 (-2.74%, 5/5) | 502.34 → 503.94 (+0.32%, 2/5) |
| accrue_256 | 1016.75 → 916.74 (-9.84%, 5/5) | 840.29 → 676.36 (-19.51%, 5/5) | 1024.79 → 923.48 (-9.89%, 5/5) |
| starknet | 9335.72 → 9303.92 (-0.34%, 4/5) | 1968.36 → 1976.89 (+0.43%, 2/5) | 9472.93 → 9463.55 (-0.10%, 3/5) |

Both large generated functions show lower CPU and memory across all
five cycles. The language source is much less sensitive. Small arithmetic
costs slightly more CPU by the median, and peak RSS on Starknet rose
0.43%. All seven Sierra images and 87 original counter vectors match.
This is a compiler optimization. No gas saving is expected.

## Independent allocation counter

The `traffic.rs` sidecar calls variable_forwarding on a clone of each
emitted function body at PostBaseline after reordering. One untimed warm
call and the measured copy must produce equal Lowered values, and the
formatted before/after images must hash identically across ABBA.
All four samples use the same release libraries as the edit check.
The instrumented process uses System instead of the CLI allocator. It
counts allocation, zeroed-allocation and reallocation requests, summing
requested bytes plus positive growth on reallocation. This covers the
whole process during that call. The reports are per-arm medians after
summing all measured functions. They do not estimate peak resident
memory or hidden phases.

| Input | Bodies | Calls | Requested bytes |
| --- | ---: | ---: | ---: |
| language | 50 | 7,912 → 7,524 (-4.90%) | 855,965 → 792,101 (-7.46%) |
| decode_16 | 1 | 1,445 → 1,379 (-4.57%) | 317,468 → 269,180 (-15.21%) |
| decode_64 | 1 | 5,409 → 5,151 (-4.77%) | 2,876,620 → 2,253,868 (-21.65%) |
| decode_256 | 1 | 21,181 → 20,155 (-4.84%) | 37,381,692 → 28,009,884 (-25.07%) |
| accrue_16 | 6 | 1,185 → 1,182 (-0.25%) | 164,308 → 154,516 (-5.96%) |
| accrue_64 | 6 | 3,881 → 3,878 (-0.08%) | 616,980 → 579,540 (-6.07%) |
| accrue_256 | 6 | 14,641 → 14,638 (-0.02%) | 2,427,572 → 2,279,540 (-6.10%) |

## Editor path

Use the unchanged snapshots/client.rs with the 215-file Starknet test
project and an occasional overlay. An edit cycle changes active and
dependency constants, order, and buffer membership. Outputs include
the class, ABI and CASM. Five ABBA cycles, twelve states per process,
fresh-build comparisons on all sixty states. The first state of each
process is excluded from its median time. Combine each arm's two
medians per cycle, then take the median across cycles.

Edit latency was 109.76 → 117.35 ms with B faster in 2/5 cycles.
Reported peak RSS was 776.12 → 775.29 MiB. All outputs matched fresh
compilations. This is an adverse latency observation with high
variation across cycles. There is no evidence of an editor speedup.

## Reproduction

Use workspace/edgeflow (8523b52b6), workspace/relationindex (e44d7789d)
and for the combined comparison workspace/projection (c19a91e9a).
The release command on each tree is

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=2
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

The edit and traffic sidecars follow Cargo fingerprints from that
cairo-test executable, without rebuilding the command-line tools.
A detached git am replay on 8523b52b6 reproduced candidate tree
fc516779ce274d2be7dd56404dedbea8cb5463ea. Additional candidate checks
were `./scripts/rust_fmt.sh`, `./scripts/clippy.sh -p cairo-lang-lowering`
and `cargo test --release --locked -p cairo-lang-lowering --lib`
(107 passed). Run `python3 review.py` in this directory to check
the receipts and Lean 4.36.0 proofs. To regenerate independently use
`python3 review.py --run /fresh/path --cumulative` on Darwin.

## Joint comparison from c19a91e9a

The earlier ownership-transfer run reported higher peak Starknet RSS.
Use a new five-cycle run from the same projected-runner binary to this
candidate, avoiding any multiplication of gains across campaigns.
All hashes and counters matched again. Both large functions improved
in every cycle. Peak Starknet RSS is flat in the new run. Starknet
wall time rose 13.28% while CPU rose 0.95%. Some small programs were
also slower. Host contention varied, and the results do not support
a blanket CLI or editor speedup.

| Input | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| language | 643.47 → 634.84 (-1.34%, 3/5) | 272.77 → 273.00 (+0.09%, 2/5) | 672.52 → 656.56 (-2.37%, 3/5) |
| decode_16 | 573.33 → 584.10 (+1.88%, 2/5) | 266.19 → 264.80 (-0.52%, 5/5) | 599.32 → 607.55 (+1.37%, 3/5) |
| decode_64 | 691.00 → 704.76 (+1.99%, 3/5) | 337.70 → 323.46 (-4.22%, 5/5) | 739.22 → 756.00 (+2.27%, 2/5) |
| decode_256 | 2008.83 → 1765.66 (-12.11%, 5/5) | 1247.69 → 1072.55 (-14.04%, 5/5) | 2042.81 → 1861.87 (-8.86%, 5/5) |
| accrue_16 | 534.20 → 552.56 (+3.44%, 1/5) | 261.81 → 260.72 (-0.42%, 4/5) | 551.58 → 563.93 (+2.24%, 1/5) |
| accrue_64 | 603.74 → 580.47 (-3.85%, 3/5) | 297.63 → 288.89 (-2.94%, 5/5) | 656.23 → 594.13 (-9.46%, 2/5) |
| accrue_256 | 1237.28 → 1037.41 (-16.15%, 5/5) | 826.99 → 679.52 (-17.83%, 5/5) | 1292.77 → 1067.06 (-17.46%, 5/5) |
| starknet | 10395.30 → 10494.38 (+0.95%, 3/5) | 1941.59 → 1940.78 (-0.04%, 2/5) | 11784.30 → 13349.66 (+13.28%, 1/5) |
