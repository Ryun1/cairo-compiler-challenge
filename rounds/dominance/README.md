# Replace quadratic dominance sets in the lowering hot path

Before measurement. Compare to 3bbc7bd24 in workspace/relation. In the
compiler the forwarding pass materializes a hash set per block, twice
per optimized function, before the optimizer knows how many dominance
queries it will need. The same algorithm serves arithmetic, guards,
matching and cursor preservation. For a chain of n blocks, storage for
all explicit sets totals n(n+1)/2 entries. Replace that with a tree of
immediate dominators, using the actual topological traversal and
nearest common ancestors at joins. Preserve the answers for unreachable
nodes and unsorted blocks, keep explicit sets available to API users,
and avoid recursion even on very deep programs.

Require agreement with an independent path-oracle over small graphs
including shuffled indices, disconnected nodes and duplicate edges.
Check the merge invariant and interval query in Lean. Require stable
output on real Cairo, branch-heavy generated cases, core and application
controls. Compare the old and new construction in release mode at
multiple sizes, including shallow graphs. Measure full compile latency
and peak memory separately. Timing with other active jobs must be
flagged. Do not report the microbenchmark as a whole-compiler speedup.

## Measurements

Compiler ac11533ff. Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one
Rayon thread. Other compiler and differential runs were active during
timing. Inspect resident size and process CPU separately from wall
time. Five full process ABBA cycles reproduced exactly the same
Sierra on every program. No consistent end-to-end speedup emerged.

| Source | Largest lowered body | Dominator entries | Construction median | CLI CPU median |
|---|---:|---:|---:|---:|
| 256-field parser | 1,025 blocks | 263,681 | 1,080,528 → 16,326 ns | 2.452 → 2.444 s |
| 256 arithmetic pairs | 1,537 blocks | 395,521 | 1,742,542 → 22,875 ns | 1.412 → 1.431 s |
| Ordinary language subset | 19 blocks | 101 | 2,041 → 468 ns | 0.722 → 0.688 s |

For the large parser the median reported peak RSS went from 1.940
to 1.911 GB. For the arithmetic case it rose from 1.076 to 1.098 GB.
These differences do not demonstrate a general reduction in process
memory. The analysis itself retains three machine words per block
before any explicit set request. Repeated profiling suggests retaining
equality maps is a larger factor. The workload subset uses all top-level
definitions preceding the first test attribute. The initial direct
attempt including test-only attributes was rejected by the ordinary CLI.

inspect.rs selects the largest PostBaseline CFG reached from each
program, compares every dominance answer against the explicit API,
and exports the entire bit matrix for independent hashing. Two ABBA
sequences have identical matrix hashes, block counts and total entries
on both implementations. Timings include constructing and dropping
the query index. Explicit enumeration and lowering are outside that
timer. Each process contributes its median per-build time over five
batches. The table takes the median across four processes per arm.

## Correctness boundary

Lean proves the meet reduction for aligned ancestor jumps, simultaneous
skips and single edges. The subtree membership theorem assumes the
tree laws, nonempty nested allocations and disjoint sibling intervals.
The reservation lemma proves a single child allocation. This does not
prove arbitrary Rust code, the runner or compiler from first principles.
The release lowering tests also exercised 32,768 six-vertex DAGs with
permuted arena indices, checking every pair by vertex deletion,
plus a nonrecursive fork with 130,001 vertices. All 106 lowering tests,
format and scoped Clippy checks passed.

Run `python3 rounds/dominance/review.py` to check the proof,
matrices, CLI receipts and execution controls. For fresh captures
use locked release builds of cairo-compile and cairo-test in
workspace/relation and workspace/domtree. Run compile.py with a new
directory followed by `5 256` and inspect_driver.py with a fresh JSON
file. Use language/examples.py with --application and
relation/fixtures.py twice, flow/core.py once, with a new output
file and `--baseline relation --candidate domtree`. All 146
application, 564 arithmetic and 738 active core counters agreed.
