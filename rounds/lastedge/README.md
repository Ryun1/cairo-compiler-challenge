# Pass ownership of backward demand to its final reader

Before implementation. The lowering pipeline frequently reorders
statements. Its backward analysis currently clones the whole demand
map at every goto. For a single complete traversal, the last edge to
a cached successor can consume that value. Count all syntactic goto
edges, treating unreachable edges as extra demand. Preserve traversal
order, match-arm ownership, the public reusable traversal and analyzer
side effects. Restrict the change to passes with value-semantic info.
Do not assume a cheap clone or a particular arrangement of branches.

Prove the copy-or-move rule independently and compare every statement
motion in lowering tests to the original traversal. Reject any change
in ordered lowering, Sierra, warnings or errors, fresh and incremental
results, caller-visible resources or public behavior. Measure the cost
of the extra bookkeeping on real application and staking workloads.
Check the entire compiler and the isolated pass, including traffic,
CPU, peak memory and elapsed time. Require repeated comparisons. Treat
adverse or mixed outcomes as such. This is independent of the VM work.

## Decision

Keep this as an independent experiment. Allocation traffic fell
in the isolated phase, with little effect on the entire compiler.
The five ABBA cycles on the busy host show mixed timings. The
staking project was slower at the median. This is insufficient to
justify integrating another traversal mode.

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread,
077c9d25b → 76eda2473. The latter follows test-only 9e3ad2090.
At pre-optimization on 861 application functions the movement
pass requested 12,206,708 → 9,035,760 bytes, down 26.0%. On 534
staking functions this was 5,174,216 → 4,158,548 bytes, down 19.6%.
At the final stage the same reductions were 8.3% and 3.4%.
These measurements count allocated bytes cumulatively.

| Whole compilation | Allocation traffic | Wall time | Peak RSS |
|---|---:|---:|---:|
| Application | −0.37% | 4,114 → 4,099 ms | 1,266.92 → 1,266.85 MiB |
| Staking | −0.14% | 3,545 → 3,631 ms | 1,195.39 → 1,196.76 MiB |

Warm edit medians were 37.20 → 36.85 ms, with one winning cycle.
Tested phase output, Sierra, canonical artifact, public resources
and diagnostic identities agreed. Scoped Clippy, rust_fmt and 176
release compiler and lowering library tests passed. The unchanged
closure of match arms and gotos is an IR invariant assumed by the
proof, which covers consumer counts and values.

Run `python3 rounds/lastedge/check.py`. To regenerate, apply
ownership.patch after productcheck, build release dependencies for
workspace/zenith and workspace/lastedge, and pass --run with an
empty output directory to that command.
