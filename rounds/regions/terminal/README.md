# Forward directly to a terminal projection

Before implementation and measurements, control e44d7789d in
workspace/relationindex, candidate workspace/terminal. Avoid copying
whole equality maps when the final arm of an external match returns
immediately after constructing fresh result or panic wrappers. Preserve
the exact representative for every query. Restrict to one incoming
edge, a terminal return, no arm effects on equality, no fresh
placeholders, no joins and no constructor relation already present in
the original map or among earlier statements of the same leaf. Compute
keys using immutable representatives. Path compression may change
storage, never the representative. Never alter user IR or diagnostics.

Check all original ordered states on normal paths, all variables in
omitted leaves against the full reference runner and all queries after
projection. Include adverse existing and repeated keys, aliasing, joins,
nonterminal arms, unsupported statements, snapshots and tracked arrays.
Model constructor freshness and noninterference with the scheduler in
Lean. Compare diagnostics exactly on invalid programs and warnings,
Sierra and original Starknet resources on valid programs. Use separate
ABBA receipts for whole-process CPU, wall, RSS, pass-level allocation
requests and incremental contract edits. Keep small and adverse results.

## Design

7a04018142a544f7dd3d93b1f424b60361d8043f on e44d7789d. Keep
the public full-state runner. The projection caller can additionally
return the result for a leaf that would otherwise be popped immediately.
It requires a binary match, exactly one remaining incoming edge, no
previous contribution and a last arm ending in return. The survivor
receives the owned original and follows the usual eager merge path.
Any join at the proposed leaf still takes the ordinary full transfer.

For equality projection the accepted edge must be external. Array
Some still receives the full transfer and all array edges use the
original variant checks. The last block is limited to eight constants
or enum, box and structure constructors. Resolve relation keys through
the predecessor's immutable representative function. A collision in
the predecessor or against any earlier local key forces fallback.
Without a collision no union is possible. Split parent links preserve
the original representatives. The new relation maps of a return
cannot be observed downstream, and these operations allocate no
placeholders. No user block is removed or reordered by this change.

Terminal.lean checks termination to a fixed label under a decreasing
rank, path splitting, resolution of fresh keys in order and equivalent
projection after arbitrary sibling updates. The model assumes the
runner's immediately popped last leaf, a pure projection, and no
external side effects from fresh insertions. It does not verify the
Rust frontend. Test builds compare complete ordered maps to the
retaining runner at ordinary exits and every variable's representative
to that runner on omitted leaves. A focused test exercises real array
pop and conversion lowering, then adversarial normalized aliases,
repeated keys and unsupported statements.

Additional candidate checks were `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked -p cairo-lang-lowering --lib`
(108 passed). A detached git am replay reproduced tree
042c0c4665d93cdd52d466d6809206811663b95e.

## Fresh process measurements

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread, other
jobs active. Five ABBA cycles with ten samples per arm and workload.
Values show process medians and the count of cycles where the
candidate's pair mean is lower. CPU is user plus system time. RSS
is peak resident memory. The Starknet row includes compilation and
execution of all 87 original project tests.

| Input | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| language | 631.34 → 631.08 (-0.04%, 3/5) | 273.29 → 273.34 (+0.02%, 2/5) | 646.50 → 643.09 (-0.53%, 2/5) |
| decode_16 | 577.88 → 594.17 (+2.82%, 1/5) | 264.97 → 264.76 (-0.08%, 4/5) | 597.52 → 613.41 (+2.66%, 1/5) |
| decode_64 | 670.76 → 660.80 (-1.49%, 3/5) | 325.77 → 324.43 (-0.41%, 4/5) | 688.36 → 680.78 (-1.10%, 3/5) |
| decode_256 | 1747.57 → 1697.68 (-2.85%, 4/5) | 1079.52 → 1067.79 (-1.09%, 3/5) | 1773.17 → 1713.86 (-3.34%, 4/5) |
| accrue_16 | 550.51 → 549.25 (-0.23%, 2/5) | 260.89 → 261.05 (+0.06%, 2/5) | 574.45 → 562.59 (-2.06%, 2/5) |
| accrue_64 | 597.93 → 611.84 (+2.33%, 0/5) | 296.50 → 293.97 (-0.85%, 3/5) | 645.69 → 647.62 (+0.30%, 2/5) |
| accrue_256 | 1140.71 → 1120.93 (-1.73%, 4/5) | 688.67 → 689.52 (+0.12%, 4/5) | 1299.42 → 1277.71 (-1.67%, 4/5) |
| starknet | 10534.82 → 10546.41 (+0.11%, 3/5) | 1906.55 → 1913.73 (+0.38%, 2/5) | 14563.04 → 14443.49 (-0.82%, 3/5) |

The decoder with 256 fields is 2.85% lower on CPU with four of
five pairs favoring B. At 16 fields median CPU rises by 2.82%.
CPU for the language file and Starknet project is essentially flat.
No general CLI improvement is established. The seven Sierra images
and 87 original application counter vectors agree exactly.

## Allocation requests

The release sidecar from [relationindex](../relationindex/README.md)
calls the public forwarding pass on each emitted PostBaseline function
after statement reordering. Each arm has two samples in ABBA order.
Use per-arm medians after summing over all bodies. Bytes count allocations
and positive growth during reallocations. They do not measure retained
memory, CLI allocations or proof cost. The instrumented client uses
System and is separate from timed binaries.

| Input | Bodies | Calls | Requested bytes |
| --- | ---: | ---: | ---: |
| language | 50 | 7,524 → 7,388 (-1.81%) | 792,101 → 779,613 (-1.58%) |
| decode_16 | 1 | 1,379 → 1,206 (-12.55%) | 269,180 → 150,204 (-44.20%) |
| decode_64 | 1 | 5,151 → 4,578 (-11.12%) | 2,253,868 → 593,964 (-73.65%) |
| decode_256 | 1 | 20,155 → 18,030 (-10.54%) | 28,009,884 → 2,368,860 (-91.54%) |
| accrue_16 | 6 | 1,182 → 1,182 (+0.00%) | 154,516 → 154,516 (+0.00%) |
| accrue_64 | 6 | 3,878 → 3,878 (+0.00%) | 579,540 → 579,540 (+0.00%) |
| accrue_256 | 6 | 14,638 → 14,638 (+0.00%) | 2,279,540 → 2,279,540 (+0.00%) |

In the decoder, quadrupling input size now approximately quadruples
requested bytes. For 256 fields the pass requests 91.54% fewer bytes.
The signed workloads are a useful unchanged control.

## Contract edits

The unchanged snapshots/client.rs driver replays edits to the active
contract and a dependency, changes overlay membership and reorders
source overrides. Every serialized class, ABI and CASM matched a fresh
database at all 60 states. Use five cycles of twelve states, excluding
the first state of each process for the reported latency medians,
then taking the median per arm within each cycle and across cycles.

Edit latency was 158.71 → 155.28 ms with B lower in 4/5 cycles.
Peak RSS was 775.23 → 775.29 MiB. The final cycle varied substantially,
including A-process latencies of 90 and 193 ms. This is weak timing
evidence and a clean correctness check.

## Reproduction and checks

All 738 active corelib tests match, with three ignored. Ten diagnostic
fixtures under both default and suppressed inlining agreed in ABBA order
on the status code, raw stdout and stderr, and emitted Sierra where
available. The local source directory is normalized only for storing
digests. All seven explicit forwarding traces match the committed
reference. These checks are complementary to the Lean model.

Use Lean 4.36.0 and `python3 check.py` here to review receipts. Add
`--retrace` to replay the forwarding traces directly with the pinned
binaries. For a new Darwin run, place the revisions above at
`workspace/relationindex` and `workspace/terminal`. In each checkout use
`CARGO_BUILD_JOBS=2 cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`
with `OPENSSL_DIR=/opt/homebrew/opt/openssl@3`. Keep release dependencies
available for the instrumentation drivers. Run
`python3 check.py --run /fresh/path` in this directory.
