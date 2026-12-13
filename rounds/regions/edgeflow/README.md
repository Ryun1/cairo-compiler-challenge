# Pass forward equality state by ownership at the last successor

Before implementation and measurement, use c19a91e9a11bd967f51ce2ab98855297bf63f1a9
in workspace/projection as a read-only control against workspace/edgeflow.
The [projected runner](../../forwarding/README.md) cuts retained state
but still clones the full equality maps on every outgoing edge. A
straight goto can transfer the original after an immutable projection.
For a match, all preceding arms must receive the same borrowed state
as before. Only the final arm can own the original. Preserve arm
order, merge order and arguments, placeholder allocation, visit order,
the public full-state runner and output artifacts. Leave terminal and
unreachable blocks unchanged.

Test each complete state against the old cloning route, including the
ordered union-find, forward and reverse maps and idempotent answers.
Verify the edge-order argument, run crate gates and use the existing
forwarding measurement script unchanged. Compare CLI CPU, RSS and
wall time separately across five interleaved ABBA cycles. Check pinned
Sierra and Starknet application counters. CPU on this shared host is
noisy. Retain adverse results and avoid inferring proving performance.

## Candidate

8523b52b68321dec4034b011c0706bd1862981d3 on c19a91e9a.
The projected runner observes the exit state once. It delivers a
borrowed state to all earlier arms and moves the original into the
final edge. The ordinary public runner still retains the whole
state and borrows even on the final edge. The equality transfer
logic itself is shared. A merge can allocate fresh placeholder IDs,
so moving a different arm to the end would change the schedule.

Ownership.lean proves that the ordered distribution, machine state
and observations of every finite prefix agree, assuming faithful
copies, a pure read and the same edge transition. The machine state
may include the visit trace, ready stack, incoming states and next
placeholder ID. No commutation of transitions is assumed. The proof
covers this model. Rust tests compare full ordered maps against the
retaining runner, check every projected answer and count movements
through the equality snapshots. The Lean cost identity removes one
logical state copy at every visited block with successors.

## Reproduction

From each compiler checkout use

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=2
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

Additional candidate checks were `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked -p cairo-lang-lowering --lib`
(106 passed). The local format-patch replay on the control reproduced
tree d1253ca3c1b66ee78bb658424840c0322215f8e0.

From this directory run `python3 review.py` for retained receipts and
Lean 4.36.0. Add `--retrace` to regenerate the lowering traces with the
pinned binaries or `--run /fresh/output` for both measurements and
traces on a fresh pair of builds. Trace extraction uses
`RUST_LOG=optimization_dump=trace` separately from timings. Restrict
counts to reachable blocks in the two explicit VariableForwarding
phases for functions in the submitted source. Both inputs and outputs
of the phases must have matching dump digests across compilers.
These logical counts are derived from the graph and transfer rule.
They exclude any hidden passes, external functions, allocations and
state size. Timing covers the entire fresh process.

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread. Five ABBA
cycles, ten observations per arm per row. Columns show per-arm medians,
relative change and cycles with a lower B pair mean. CPU is user plus
system in the child process. RSS is peak resident memory. The Starknet
row combines compilation and execution of the original project tests.

| Workload | State copies | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: | ---: |
| accrue_16 | 409 → 159 | 474.79 → 477.09 (+0.48%, 2/5) | 260.49 → 260.53 (+0.01%, 3/5) | 479.45 → 480.78 (+0.28%, 3/5) |
| accrue_256 | 6649 → 2559 | 1094.38 → 1065.55 (-2.63%, 3/5) | 814.45 → 834.99 (+2.52%, 1/5) | 1102.71 → 1078.38 (-2.21%, 3/5) |
| accrue_64 | 1657 → 639 | 517.52 → 519.15 (+0.32%, 2/5) | 298.65 → 299.99 (+0.45%, 3/5) | 522.98 → 521.83 (-0.22%, 2/5) |
| decode_16 | 378 → 142 | 478.06 → 480.24 (+0.45%, 2/5) | 264.90 → 265.36 (+0.17%, 2/5) | 482.69 → 485.07 (+0.49%, 2/5) |
| decode_256 | 6138 → 2302 | 1794.62 → 1682.84 (-6.23%, 5/5) | 1226.23 → 1221.22 (-0.41%, 3/5) | 1802.29 → 1693.36 (-6.04%, 5/5) |
| decode_64 | 1530 → 574 | 571.60 → 568.68 (-0.51%, 5/5) | 335.72 → 335.80 (+0.02%, 3/5) | 578.06 → 573.31 (-0.82%, 5/5) |
| language | 866 → 335 | 571.26 → 563.65 (-1.33%, 3/5) | 272.82 → 272.53 (-0.11%, 3/5) | 579.00 → 570.12 (-1.53%, 3/5) |
| starknet | — | 8349.28 → 8331.67 (-0.21%, 2/5) | 1862.81 → 1920.09 (+3.07%, 0/5) | 8401.46 → 8391.66 (-0.12%, 3/5) |

The 256-field parser shows a repeatable ~6% compile time decrease.
The broad language source and Starknet application have mixed CPU
results. Peak RSS for the Starknet suite increased by 3.07% and for
256 signed operations by 2.52%. Moving a value preserves its capacity
while cloning may resize buffers. The allocation history and allocator
impact are unmeasured. Do not count this as a memory reduction.
All seven Sierra digests matched prior receipts, and all 87 application
tests preserved resource counters in every sample. There is no
execution or proving gain attributed to this change.
