# Locate compiler costs in unmodified Starknet applications

Pre-measurement boundary. Profile workspace/terminal (7a0401814)
with the original 87-case Starknet project and the pinned staking
benchmark from ../../flow/staking_setup.py. Link staking.rs directly
to the same release graph as cairo-test. Use CPU samples only for
localization, avoiding any time or memory claim from a sampled run.
Exclude idle threads and account for repeated frames in a recursive
stack before ranking costs. Compare the selected candidate on fresh
release processes and check exact diagnostics, application counters,
staking Sierra, and relevant pass-level or allocation results. Prefer
a change addressing a recurring cost on both paths.

## Exact size hypothesis, before implementation or timed comparison

Independent branch on c840735f2 (workspace/singletons), proposed
candidate workspace/exactsize. Profiles on its parent indicate recurring
time in the CASM size query even after accounting for nested lowering.
Inlining and later optimization need the exact instruction count in
field words of the existing dummy program. Neither caller uses that
program's variable locations or emitted debug references. Skip those
collections, keep all program, registry, AP, branch, reference, constant,
circuit and relocation checks, and stream instruction sizes without
retaining unneeded instructions. Preserve full output for public
callers. Keep estimation errors, including offset overflow handling,
and dummy callee subtraction unchanged. The inline model is still a
proxy for final linked code with real callee costs.

Compare the size and error paths to full compilation in backend tests,
and every invoked estimate on both real projects using a separate
instrumented driver. Check pass call counts, allocation traffic,
diagnostics and emitted programs. Use five fresh-process interleaved
ABBA cycles per CLI case, with CPU, RSS and wall time reported separately
from instrumented estimates under shared load. Include unchanged and
adverse results. The expected benefit is compiler latency and memory.
No effect on code generation or proof resources is intended.

## Profile

The pre-change Apple M4 Max profile samples a new process every
three milliseconds for up to forty seconds. The percentages below
are stack frequencies. Waiting and sleeping leaves are filtered by
[the parser](sample_graph.py). Each stack contributes once to each
applicable category even when a frame appears more than once. Use
the deepest estimate frame to classify work, and exclude samples
inside another lowered body or Sierra function generation below that
frame from the direct cost. Inclusive counts would credit the estimator
for producing code the final program can still need.

| Stack category | 87-test application | Staking |
| --- | ---: | ---: |
| All selected | 5,552 | 1,960 |
| Test compilation or compile_prepared_db_program | 2,843 | 1,838 |
| Any estimate on stack | 1,573 | 712 |
| Nested body work under deepest estimate | 1,111 | 491 |
| Direct estimate samples | 462 | 221 |
| Builder construction among direct samples | 295 | 147 |
| Backend compilation among builder samples | 225 | 86 |
| Dummy assembly among direct samples | 124 | 52 |

Direct size work appeared on 16.25% and 12.02% of compilation samples.
This identified a bounded opportunity. The raw Darwin call graphs
contain local paths. [profile.json](profile.json) keeps the classified
counts, digests, tool revisions and source pins. Review with
`python3 profile_cost.py` or collect new local graphs with
`python3 profile_cost.py --record /fresh/profile` after building the
parent revision and verifying the staking dependencies.

## Implementation and proof boundary

fcc7965b7163ce979ccc4dff19a75a5792c0f6f6 on c840735f2.
Only debug clients collect function location maps. Both consumers
of the backend run the same validation and instruction builders.
The ordinary client stores full instructions and debug references.
The size client counts the very same instruction stream and stores
one word offset per statement plus each instruction that requires
a relocation. It performs all target lookups and applies each
relocation after checking constant-segment limits. A width change
is an error. Extra branches receive cloned annotations through a lazy
iterator, avoiding per-statement temporary vectors. The public full
compiler still returns its normal debug data. No alternate tariff,
entry code or modeled constant cost enters the estimate.

[Sizing.lean](Sizing.lean) models the four immediate operand positions
changed by relocations, arbitrary targets including backward jumps,
the full and sparse relocated streams, all statement prefix offsets
and subtraction of three words per dummy. The model assumes the same
validated instruction stream and one ordered in-bounds relocation per
relocated instruction. It treats other widths as opaque naturals.
This is a proof about consuming that stream. It does not verify Rust
or prove the inline estimate equals a final linked function's size.

Backend tests compare exact words, adjacent limits including constant
segments and equality of compilation errors. Local checks included
`./scripts/rust_fmt.sh`, `./scripts/clippy.sh` with the four changed
packages and `cargo test --release --locked --lib` with the same
packages (137 passed). The package selection was
`-p cairo-lang-sierra-generator -p cairo-lang-sierra-to-casm -p cairo-lang-runnable-utils -p cairo-lang-compiler`.
A clean git am replay reproduced tree
5ae1b4c650c7a1be7fd55f129c31db6d2bf3eecf.

## Measurement boundaries

Use the same Cargo graph as cairo-test for both [sidecars](client.rs).
The [instrumented client](estimates.rs) installs an estimator callback
on a fresh database, preserving optimization settings. Resolve nested
Sierra generation first. Measure allocations while building the dummy
Sierra and then while lowering it to CASM. The compact client
independently performs a full ordinary build on every input outside
those counters and asserts exact agreement. A digest covers the ordered
series of statement count, dummy count, total words and adjusted size.
A system allocator wrapper counts requests and positive realloc growth
on the compiling thread. These aggregate bytes are separate from
peak memory. The ordinary timed client has no allocator wrapper,
estimator callbacks or shadow builds. CPU is user plus system time.

**Additional allocation check before running that sidecar.** In
addition to instrumenting size queries, count requests through the
entire ordinary compiler, without an estimator override or duplicate
lowering inside the process. The global counters include compiler
setup and all worker threads through the point where the Sierra
program is returned. Check raw and canonical program digests against
the ordinary release measurements. Report aggregate requested bytes
and calls separately from process RSS and timing.

**Additional timing control.** After the initial five application
cycles, CPU fell by 2.65% but peak RSS rose 0.94% and four wall-time
pairs favored A. Individual processes spent between 1.72 and 5.09
times their CPU time in elapsed time. Before completing the staking
capture, register five more cycles in reverse BAAB order for both
fresh projects with identical graphs and instrumentation boundaries.
Keep the two series separate. Record system load at launch. Neither
shared-host series is a controlled single-user latency measurement.

## Query validation

On each run, the application produced 860 functions and 128,723
statements. Staking produced 535 functions and 84,555 statements.
The original and canonical Sierra digests agree across both application
sidecars, normal execution and both compiler builds. Staking also
matches both digests from the unmodified upstream benchmark driver.
All estimate streams match and no project estimate overflowed.

| Project | Estimates | Sierra statements in estimates | Dummy callees | Adjusted words |
| --- | ---: | ---: | ---: | ---: |
| Starknet application | 4,104 | 321,185 | 3,671 | 517,188 |
| Staking | 2,436 | 174,736 | 2,573 | 213,681 |

[overflow.rs](overflow.rs) keeps one live AP-relative reference at
the edge of the signed 16-bit offset range. For 32,767 and 32,768
stores, full and compact compilation return 32,768 and 32,769 words.
At 32,769 stores both report OffsetOverflow for the same variable,
introduction point and edge from statement 32,768 to 32,769. The
compiler's existing decision to decline inlining on this error is
unchanged.

### Per-estimate aggregate work

One ABBA cycle per project. Medians over two fresh processes per
arm, counting all estimate calls as described above.

| Project and stage | Allocation calls | Requested bytes |
| --- | ---: | ---: |
| app assembly | 1,520,140 → 1,497,322 (-1.50%) | 231,900,878 → 218,309,738 (-5.86%) |
| app backend | 8,228,930 → 6,757,430 (-17.88%) | 1,070,686,424 → 854,720,436 (-20.17%) |
| app combined | 9,749,070 → 8,254,752 (-15.33%) | 1,302,587,302 → 1,073,030,174 (-17.62%) |
| stake assembly | 890,627 → 876,732 (-1.56%) | 129,799,886 → 121,895,362 (-6.09%) |
| stake backend | 4,249,998 → 3,449,430 (-18.84%) | 566,262,342 → 451,295,935 (-20.30%) |
| stake combined | 5,140,626 → 4,326,162 (-15.84%) | 696,062,228 → 573,191,297 (-17.65%) |

Across these estimates, both applications request about one fifth
fewer backend bytes. The combined reduction is 229.6 MB on the
application and 122.9 MB on staking. This measures allocator traffic
inside estimates only.

### Fresh process results

Five ABBA cycles, per-arm medians over ten processes. Each cell
includes the percent change and the count of cycles where the
candidate pair mean is lower. The internal compiler timer starts
before setting up the database and stops after returning the Sierra
program. Entire process measurements include emitting raw and
canonical Sierra to disk. Host is the same Apple M4 Max, macOS
15.3.1, Rust 1.97.1, one Rayon thread, with substantial contention.

| Project | Compiler elapsed ms | Process CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: | ---: |
| app | 18140.59 → 18328.03 (+1.03%, 1/5) | 5604.81 → 5456.39 (-2.65%, 4/5) | 1251.91 → 1263.73 (+0.94%, 2/5) | 18853.57 → 18935.93 (+0.44%, 1/5) |
| stake | 16246.87 → 17123.07 (+5.39%, 0/5) | 4721.49 → 4758.06 (+0.77%, 3/5) | 1192.27 → 1189.77 (-0.21%, 3/5) | 16610.02 → 17425.74 (+4.91%, 0/5) |

Application CPU is 2.65% lower in this series. Staking CPU is 0.77%
higher, and all five staking elapsed-time pairs favored the control.
The allocation savings do not establish a uniform developer speedup.

### Whole compilation allocation requests

One ABBA cycle over the ordinary compiler, without shadow builds.

| Project | Allocation calls | Requested bytes |
| --- | ---: | ---: |
| app | 46,208,682 → 44,714,604 (-3.23%) | 6,993,334,203 → 6,763,886,116 (-3.28%) |
| stake | 33,899,622 → 33,085,204 (-2.40%) | 4,381,620,989 → 4,258,883,004 (-2.80%) |

This reproduces the absolute savings observed inside the estimates.
The reductions are much smaller as a share of the whole workload.

### Unmodified CLI

Five ABBA cycles, same reporting conventions. Seven standalone
Sierra digests and all 87 Starknet app counter vectors match.

| Input | Process CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| language | 703.49 → 693.89 (-1.36%, 1/5) | 272.85 → 272.79 (-0.02%, 3/5) | 2746.94 → 3036.14 (+10.53%, 1/5) |
| decode_16 | 645.26 → 661.55 (+2.52%, 1/5) | 264.37 → 264.15 (-0.08%, 3/5) | 2292.82 → 2435.44 (+6.22%, 1/5) |
| decode_64 | 713.33 → 718.09 (+0.67%, 3/5) | 319.85 → 321.42 (+0.49%, 2/5) | 1525.31 → 1555.21 (+1.96%, 3/5) |
| decode_256 | 1782.68 → 1784.53 (+0.10%, 3/5) | 990.15 → 990.73 (+0.06%, 4/5) | 3749.43 → 3673.42 (-2.03%, 2/5) |
| accrue_16 | 610.20 → 608.13 (-0.34%, 3/5) | 261.40 → 261.21 (-0.07%, 2/5) | 1202.29 → 1219.53 (+1.43%, 3/5) |
| accrue_64 | 633.33 → 664.75 (+4.96%, 0/5) | 290.45 → 293.88 (+1.18%, 2/5) | 854.66 → 919.53 (+7.59%, 1/5) |
| accrue_256 | 1058.14 → 1076.74 (+1.76%, 1/5) | 664.87 → 660.84 (-0.61%, 3/5) | 1912.63 → 2117.29 (+10.70%, 2/5) |
| starknet | 10714.73 → 10577.62 (-1.28%, 4/5) | 1901.63 → 1903.21 (+0.08%, 3/5) | 17565.70 → 17852.73 (+1.63%, 3/5) |

Process CPU fell 1.28% on the original Starknet CLI. The 64-input
accrual control rose 4.96% with all five pairs favoring the baseline.
RSS was generally close. The CLI results do not support a broad
speedup.

### Reverse-order control

Five new BAAB cycles on the same pinned graphs. Wall and compiler
elapsed times changed substantially between series. During this
capture the one-minute load average at process launch ranged from
34.18 to 37.67 for the application and from 36.99 to 39.99 for
staking. This 14-core host remained heavily shared.

| Project | Compiler elapsed ms | Process CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: | ---: |
| app | 11571.92 → 10605.65 (-8.35%, 4/5) | 5351.21 → 5172.00 (-3.35%, 5/5) | 1261.23 → 1259.38 (-0.15%, 2/5) | 11896.23 → 10869.98 (-8.63%, 4/5) |
| stake | 9833.31 → 9256.11 (-5.87%, 5/5) | 4552.79 → 4416.13 (-3.00%, 4/5) | 1194.73 → 1194.91 (+0.02%, 3/5) | 9969.29 → 9447.35 (-5.24%, 5/5) |

The application CPU reduction held in both series, with nine
of ten pairs favoring compact estimation. The staking CPU median
and the elapsed-time medians changed sign. The most reproducible
effect here was reduced allocation traffic.

## Reproduction

The [corelib](core.json) receipt verifies zero changes across 738
active tests, with the same three ignored cases. Ten additional
[diagnostic fixtures](diagnostics.json), in default and avoid-inlining
modes, agree across ABBA on exit status, stderr, stdout and emitted
Sierra where present. The comparison precedes source path normalization.

Review the receipts and Lean 4.36.0 model from this directory.

```sh
python3 measure_size.py
python3 volume.py
python3 mirrored.py
```

For a fresh Darwin run, put clean compiler worktrees at the two
commits in [projects.json](projects.json) under workspace/singletons
and workspace/exactsize respectively. Keep workspace/base for the
upstream inputs. In each of the comparison worktrees use
`OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=2 cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
Preserve the dependency graph and Cargo fingerprints for linking.
Then from this directory run the following with a fresh output path.

```sh
python3 ../../flow/staking_setup.py
python3 measure_size.py --run /fresh/path
python3 volume.py /fresh/path/volume.json
python3 mirrored.py /fresh/path/mirrored.json
```
