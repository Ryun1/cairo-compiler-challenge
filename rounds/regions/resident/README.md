# Reuse immutable CASM body data between default Starknet executions

**Before implementation and timed comparison.** The parent compiler's
87-test release profile in [contracts](../contracts/README.md) spends
1,976 of 5,552 selected samples inside prepared-context execution,
including nested calls. Conversion of the same words to field elements
is visible on this path. Separately, assembly and rendering hint text
recur while preparing these calls. Use c840735f2 in workspace/singletons
as a standalone direct control. The candidate in workspace/resident
will keep one immutable body per SierraCasmRunner. It must not cache a
result, function-specific prefix, class or argument lookup, VM, trace,
gas, proof, resource counters, Starknet state, hint processor or any
mutable hint updates. Keep the caller-controlled prepared context and
custom hint factory API. Preserve constant segments, raw words converted
to field elements, footer, header, builtins, shifted hint positions,
the exact last-writer-wins hint mapping, invocation order and failure
behavior. Preserve parallelism and recursion without a global cache.

Require a Lean model of composition, focused and differential tests
including distinct entry points and mutable custom contexts, paired
release ABBA on all 87 original Starknet tests and active corelib
tests with exact per-test counters, and uncached first-call controls.
Report fresh CLI and execution-only results separately. Record RSS and
any slowdowns. This is an execution setup experiment for developers.
The number of guest instructions and proof resources should not change.

## What can be shared

Each runner owns a single OnceLock tied to its immutable
RunnableBuilder. No external key or cross-class cache is involved.
The stored input contains the compiled instructions and constant
segments converted to VM words, the body hint parameters, and the
body name dictionary. Ordinary calls generate a new wrapper with
the exact entry point, signature and builtins for that function.
The entry code is converted to words first. Body hint PCs shift by
the actual encoded header length. The footer is emitted last and
must be hint-free. If a body hint name also appears in the header,
the body wins, exactly as when visiting the header before the body.

Each default call gets its own data, mutable hint dictionaries, user
arguments, VM and hint processor. Gas, tracing, profiling, storage,
rollback and the choice of class and entry point remain with the
existing runner and syscall code. Nothing about those choices enters
the stored body. OnceLock initialization finishes before constructing
the VM or making any nested call. A caller supplying prepared
bytecode or a custom hint processor keeps the existing path and
can modify public data before execution.

[Body.lean](Body.lean) checks pointwise field conversion through the
full sequence of header, body, segment and footer words, the exact
ordered hint PC shift including non-unit instruction widths, and
last-write-wins resolution even for colliding names. The model treats
the instruction encoder and field conversion as given functions. It
does not prove Rust ownership, VM or syscall correctness.

## Measurement design

Keep the stock CLI boundary and a separate instrumented client.
Measure the unmodified cairo-test CLI with resource reporting and a
single Rayon thread. The application suite runs five ABBA cycles. The
larger corelib suite runs two ABBA cycles. Each fresh CLI process must
match the original resource vectors for every active test and the
set of ignored cases. The test compiler and runner use the original
project and all normal entry points, without test filtering.

The separate [client](client.rs) loads the original 87 test cases in
declaration order through TestCompiler. It instantiates the runner
with the same metadata configuration. Five ABBA cycles measure VM
calls in sequence, including default context and VM setup, panics
and nested calls. The internal timer excludes compilation, runner
construction, result logging and dropping returned memory. Show the
first invocation separately to expose initialization costs. Entire
sidecar process CPU, RSS and wall include compiler and startup.

A separate ABBA audit enables profiling and executes both the default
and publicly prepared paths for all 87 cases. Require identical
relocated memory, return or panic data, gas, resource counts, syscall
counts and complete profiling records within each process. Check
per-test memory digests across compilers too, distinguishing an absent
cell from a present zero and using 32-byte big-endian values. The
default and prepared paths in the candidate share default nested
calls. The original compiler is the independent control for those.

Count allocation requests during the default calls with a separate
untimed process. Include setup of the static body in the first call.
Retain per-call observations and separate first-call and subsequent
costs. Require the same ordered return and gas data as the timed run.

## Build and snapshot differential

c8c75c7ee8ad519bde73bf870aeb233674e09deb on c840735f2.
A detached git am replay reproduced tree
68501dbfd51696d5dd5e8f7e504ec8c9d0674492. Local gates included
`./scripts/rust_fmt.sh`, and the scoped lint and test commands below.

```sh
packages=(-p cairo-lang-runner -p cairo-lang-casm-run -p cairo-lang-test-runner)
./scripts/clippy.sh "${packages[@]}"
RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1 cargo test --release --locked --lib --no-fail-fast "${packages[@]}"
```

Both new tests pass. The assembly test varies prefix lengths around
two constant segments, a negative immediate, repeated hint names and
a footer, then mutates the returned VM inputs. The concurrent execution
test compares memory, value or panic, gas, resources, syscall counts,
profiles and selected input state between the default and prepared
paths across distinct functions and arguments. Changing an immediate
in a public prepared context changes only that execution.

**Two existing profiling test groups still fail.** Run the test
command on both revisions in a dedicated checkout. The control
passed 31 tests, the candidate 33. The other two groups fail on both.
[profiles.py](profiles.py) verifies exact equality of the failure
reports from the first mismatching case through the last diff, with
only the checkout prefix normalized. The major cases cover account
validation and ERC20 transfer (735 lines). The profiling case covers
the constant Pedersen fixture (48 lines). The recorded expectations
predate changes to generated code. Keep snapshot review separate from
this runner patch. Reproduce the comparison by saving stdout and
stderr of each complete run and using
`python3 profiles.py /tmp/base.log /tmp/candidate.log c8c75c7ee8ad519bde73bf870aeb233674e09deb /fresh/profiles.json`.

## Results on Apple M4 Max

macOS 15.3.1, Rust 1.97.1, one Rayon thread, shared host. Values
are medians across fresh processes for each arm. Each percentage
shows the relative change followed by how often the candidate
pair mean was lower than the control pair mean within a cycle.

In all four profiled audit processes, memory matched across all
14,800,097 cells of the 87 returned VM memory images. The within-run
differential comparisons passed for both execution paths. The
ordered result digests also match across the profiled and timed
drivers.

**Sequential driver.** Includes the first initialization. The first
test in this suite was `test_dispatcher_serialization`. Its overhead
is material, so the observed gains apply to a batch of calls sharing
a runner.

| Path | First call ms | Remaining 86 ms | All calls ms |
| --- | ---: | ---: | ---: |
| VM | 29.96 → 37.56 (+25.38%, 2/5) | 6059.90 → 1905.75 (-68.55%, 5/5) | 6086.95 → 1937.84 (-68.16%, 5/5) |

Each column uses its own median. Summed execution times exclude
compilation and returned-memory destruction. The process row below
includes both.

**Fresh processes.** The first row uses the sequential driver.
The other two include compiling, running and reporting every
test via the ordinary cairo-test binary with resource output.

| Workload | CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: |
| Sequential application | 10690.02 → 7183.88 (-32.80%, 5/5) | 1879.36 → 1878.73 (-0.03%, 2/5) | 13155.03 → 10109.24 (-23.15%, 5/5) |
| CLI Starknet | 10600.66 → 7263.75 (-31.48%, 5/5) | 1915.25 → 1881.83 (-1.75%, 4/5) | 15026.37 → 10933.32 (-27.24%, 5/5) |
| CLI corelib | 63487.93 → 33031.93 (-47.97%, 2/2) | 4066.08 → 3818.08 (-6.10%, 1/2) | 96633.93 → 48840.71 (-49.46%, 2/2) |

All 87 application and 738 active corelib counter vectors matched
in every stock run, and the same three corelib cases stayed ignored.
The large CPU gains on these suites were consistent across cycles.
Peak RSS in the corelib runs was variable and the candidate did
worse in one cycle. Two cycles are too few to suggest a reliable
memory improvement there. Neither suite measures prover speed.

**Allocation traffic.** One additional ABBA cycle over the
87 sequential application invocations. The meter counts system
allocator requests including reallocations and requested bytes
including positive reallocation growth. These are totals across
calls, distinct from peak resident memory.

| Calls | Allocation requests | Requested bytes |
| --- | ---: | ---: |
| First | 392,739 → 402,592 (+2.51%) | 61,829,232 → 70,636,101 (+14.24%) |
| Remaining 86 | 64,062,481 → 3,686,929 (-94.24%) | 10,106,328,013 → 6,986,399,133 (-30.87%) |
| All 87 | 64,455,220 → 4,089,521 (-93.66%) | 10,168,157,245 → 7,057,035,234 (-30.60%) |

The first call prepares an immutable body as well as the actual VM
inputs. Later calls still copy the words and create fresh mutable
inputs but avoid repeatedly assembling the same body and converting
its words. This removes over 60 million allocator requests in this
suite. A single call to a new runner can cost more than before.

## Reproduction

Review the receipts and Lean 4.36.0 model here with
`python3 measure_runner.py`, `python3 requests_vm.py` and
`python3 profiles.py`. For a fresh Darwin comparison, use two
clean worktrees at the commits in [audit.json](audit.json) under
workspace/singletons and workspace/resident. In each use
`OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=2 cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
Retain the Cargo dependencies and fingerprints. The drivers link
directly against the corresponding cairo-test graphs. Then use
`python3 measure_runner.py --run /fresh/path` and
`python3 requests_vm.py /fresh/path/requests.json` here.
The library test control above can be collected independently.
