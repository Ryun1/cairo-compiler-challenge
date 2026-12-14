# Batch lowering statement edits without changing the movement analysis

Before implementation. Independent follow-up on c9d332af8
(ownedblocks). The ordinary release profiles in ../contracts
show 93 application and 28 staking compilation samples in
`reorder_statements` as the deepest Cairo frame. Many optimization
strategies invoke this pass several times. Today it eagerly clones
moved statements into per-block edit vectors, then shifts the
remaining suffix once per insertion and removal. Try lighter source
descriptors and a bounded number of suffix traversals. Recognize
exact identity plans before cloning payloads where possible.

Keep every analysis decision, block and statement source, input
location, tie order and dropped value unchanged. Read all incoming
payloads from the original graph. Applying changes must be exactly
equivalent to the original stable descending-index sort followed by
single insertion or removal at each step. In particular, an erase
after an insert at one position may erase the freshly inserted
statement. Do not appeal to presumed uniqueness of destinations,
acyclic cross-block moves or statements having distinct values.
Require differential checks over arbitrary tied operations,
the prior lowering algorithm and whole releases. Model the edit
law separately in Lean.

Measure the ordinary compiler and isolated pass on the two real
projects using ../ownedblocks/evaluate.py. Keep resource vectors,
IR order, diagnostics, editor states and all generated programs
identical. Check small, unchanged and cross-block cases as well as
larger lists of moves. Retain adverse and neutral results. Focus on
whole-project impact instead of treating large edit-list behavior
as a typical compile speedup.

## Implementation and checks

be9adca5a78c96f97d54718e9f057b0a0b5c2a66. Independent git am replay
on c9d332af8 reproduced tree d982acdf48dfd039e7d71b2b823699fd2953d827.
Each stable-sorted edit carries the location of its original source,
or no source for an erase. Compare the resulting source sequence
with the original by applying the edits to labels. Skip exact
identities. Collect every other insertion payload before mutating
the graph. Leave the original prefix in place and move consecutive
parts of the suffix into a shared reverse buffer. This reduces an
insertion to a push and an erase to a pop, including at tied indices.

[Movement.lean](Movement.lean) proves the sweep equivalent to
ordinary vector edits for descending indices. A legal erase cannot
pop an empty suffix. Mapping labels to values commutes with the
reference procedure. A symbolic identity thus preserves the actual
statement sequence for every assignment of values. This does not
prove the Rust implementation or the underlying analysis.

The cfg(test) implementation additionally replays the previous edit
algorithm at every lowering call and compares the result. Synthetic
tests enumerate legal tied edit scripts through four edits and
four initial statements. All 114 lowering library tests passed.
Formatting and scoped Clippy passed.

```sh
./scripts/rust_fmt.sh
./scripts/clippy.sh -p cairo-lang-lowering
cargo test --release --locked --lib -p cairo-lang-lowering
lean -j1 -M1000 -DwarningAsError=true Movement.lean
```

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread and
concurrent unrelated builds. All 87 application and 738 corelib
resource vectors agreed. Three core print tests remained ignored.
The 20 diagnostic and mode combinations matched. Original and
canonical Sierra hashes agreed across all project runs, including
862 functions and 129,552 statements for the Starknet suite and
535 functions and 84,417 statements for staking. Incremental
and clean compilation agreed on every one of 60 editor states.

Across one A B B A capture, averaging each pair, fresh Starknet
compilation requested 233 MB less allocation traffic, and
staking requested 125 MB less. Isolated replays preserve ordered
IR hashes before and after every pass.

| Project and boundary | Allocation requests | Requested bytes |
|---|---:|---:|
| Starknet compile | 41,543,432 → 41,038,280 (−1.22%) | 6,615,068,918 → 6,382,636,487 (−3.51%) |
| Staking compile | 31,460,794 → 31,201,042 (−0.83%) | 4,151,228,196 → 4,026,586,806 (−3.00%) |
| Starknet before optimization | 68,366 → 47,668 (−30.28%) | 20,306,880 → 12,135,416 (−40.24%) |
| Starknet after baseline | 58,726 → 40,308 (−31.36%) | 15,483,868 → 8,234,364 (−46.82%) |
| Starknet at final | 63,818 → 45,307 (−29.01%) | 18,710,560 → 11,324,020 (−39.48%) |
| Staking before optimization | 32,924 → 23,988 (−27.14%) | 9,038,520 → 5,160,888 (−42.90%) |
| Staking after baseline | 36,994 → 25,084 (−32.20%) | 10,026,344 → 4,655,944 (−53.56%) |
| Staking at final | 40,129 → 28,199 (−29.73%) | 11,721,736 → 6,287,528 (−46.36%) |

Timing used ten fresh processes per arm. Each cell gives medians
and the number of A B B A rounds with a smaller candidate mean.

| Project | Compiler elapsed ms | Process CPU ms | Peak RSS MiB | Wall ms |
|---|---:|---:|---:|---:|
| Starknet | 8,272 → 8,568 (+3.58%, 2/5) | 5,307 → 5,114 (−3.62%, 4/5) | 1,294 → 1,272 (−1.73%, 5/5) | 8,532 → 8,850 (+3.73%, 2/5) |
| Staking | 8,241 → 8,375 (+1.62%, 1/5) | 4,595 → 4,540 (−1.20%, 2/5) | 1,208 → 1,198 (−0.76%, 5/5) | 8,410 → 8,532 (+1.46%, 1/5) |

Starknet CPU and both peak memory series support the reduced work.
Staking CPU was mixed and both elapsed times worsened under load.
For edits, take the median of eleven updates per process after
the first load, then mean per arm per seed and median across seeds.
Update latency went from 88.19 to 70.95 ms (4/5) with substantial
scatter. Editor peak RSS changed from 776.53 to 776.45 MiB (3/5).
The strongest evidence concerns allocation traffic, with limited
confidence in wall-clock improvements on this host.

## Reproduction

Run `python3 check.py` to verify the retained receipts and Lean proof.
To recapture, use clean workspace/ownedblocks and workspace/movement
trees for the revisions above. In each tree build and retain the
dependency graph with this command.

```sh
OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1 \
  cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

From this directory, with the challenge workspace/base checkout in
place, run `python3 ../../flow/staking_setup.py` then
`python3 check.py --run /fresh/output/directory` on Darwin.
