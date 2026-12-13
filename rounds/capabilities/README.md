# Target-aware arithmetic

Baseline perf/partition e6c426dc51cb7c839504e2e4d61fe9b129c74861.
Read the target's versioned Sierra allowlist before planning. Use that same
snapshot for admission. The hypothesis is that ordinary checked source can
still compile under partial arithmetic support. Prefer one directional
witness when two-sided constraints are missing, the converse for a missing
directional cast, or keep the checked path. Never substitute a hash algorithm.
Keep a live Pedersen call visible to final validation on a target denying it.

Measure default class identity, admission, used operations, ABI, selectors,
VM counters and estimated gas independently. Check both compile modes, old
and new list formats, version gates and a repeated database policy switch.
Use matched ABBA order on deterministic counters. Check boundary inputs,
panics and witness choices including unsupported masks. Risks include
hiding a required libfunc, introducing an unavailable operation, stale
Salsa results and unintentionally changing the default target. Restricted
lists are synthetic tests of the compiler API. No network or proof-time
inference. No changes to the judge.

## Pedersen boundary experiment

Before the extra runtime probe, use the unchanged bundled ERC20 implementation
with a library dispatcher so the keys come through the entry point. Compare
the same default policy in ABBA order on both compilers. Expect zero hash
calls for a scalar read, one per account key and two for the allowance pair.
Also check the existing zero-value transfer. Count actual runner builtins
and storage syscalls, including the dispatcher. These are execution counts
for these inputs, independent of the static number of sites in the class.

## Results

Candidate perf/backend-capabilities at 72046497258d0767c988aa2a0e360807827fad78,
measured on Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1,
Lean 4.36.0. All comparisons use one Rayon thread and deterministic ABBA
counters or output comparisons. No wall-clock or prover claim.

The normal and size-search CLI each accepted 11 previously rejected
arithmetic cases. The cases are two contracts with synthetic restrictions,
including an old-style list, a future stable version and an already deprecated
operation. Both modes checked ABI and ordered selectors against the unrestricted
class. All five default contract JSON outputs were byte-identical per mode.
The three-method arithmetic class took 249 serialized Sierra words with
all options, 257 without two-way constraints and 259 without any of the
five optional bounded operations tested. The single-arm class took 156 words
normally, 160 without directional casts and 169 with neither kind of split.
Fallback can carry a size and execution cost.

The host API is cairo_lang_lowering::optimizations::OptimizationTarget.
Install the policy on a mutable database before compilation. The standalone
Starknet compiler derives it from the selected list and emitter version.
Host settings describe choices available to the optimizer. A host still
has to validate the entire class. In particular the driver exercising
host policies can contain ordinary casts required by source or corelib.
Only the CLI experiment checks class admission. No operation is emulated
by changing its mathematical meaning.

The 13 existing arithmetic tests, 87 Starknet cases and 37 SHRiNCS tests
had identical default counters, including gas estimates, in both compilers.
All seven application classes had identical measured sizes, compiled hashes,
ABIs and selectors. This round extends target coverage. It does not yield
a default gas reduction.

### Execution under restricted optimizer policies

A separate host experiment ran 14 tests with 2,222 assertions, ordered
effects and two expected panic payloads. It covered all byte inputs across
seven functions. Each comparison used the same compiler with full support
as A. A/A was stable. These are runner gas estimates including the harness.

| Batch | Full | No two-way split | No directional cast | Five bounded operations disabled |
|---|---:|---:|---:|---:|
| 64 byte shifts | 107,180 | 207,660 | 107,180 | 220,460 |
| 15 nested comparisons | 32,350 | 32,350 | 33,850 | 65,800 |
| 64 guarded encodings | 138,900 | 202,260 | 138,900 | 288,020 |
| 64 products and ten digit splits | 101,800 | 101,800 | 101,800 | 206,280 |

Disabling optimizer-introduced upcasts matched the last column on these
batches. A one-sided shift cut the checked case from 1,462 to 1,223 steps
and 128 to 103 checks but increased holes from 591 to 652. Both witnesses
together used 1,003 steps, 64 checks and one hole. This is evidence for
comparing branch padding over complete functions before choosing a
representation. These are differences between policies on the candidate,
not a speedup over the previous compiler.

### Pedersen

The stock source at 5972a12ed already has explicit Pedersen support in
corelib, the Starknet plugin, Sierra, the cost tables and CASM builtin
lowering. The fork separately added constant evaluation in 1d85b3366.
On a list excluding pedersen and hades_permutation, ordinary felt252
addition compiled unchanged. Reading a Map with a dynamic key failed
validation on both compilers. A fixed pedersen(1, 2) passed on the earlier
fork because optimization erased the call. The candidate leaves this live
call for the final policy check, which now rejects it. This deliberate
change does not provide a general source-level hash ban.

| ERC20 dispatcher operation | Pedersen invocations | Storage reads | Storage writes |
|---|---:|---:|---:|
| get_name | 0 | 1 | 0 |
| balance_of | 1 | 2 | 0 |
| allowance | 2 | 2 | 0 |
| transfer of zero | 2 | 4 | 4 |

Both compilers agreed. The deployment and state of a live token are outside
this probe. The storage layout of corelib remains Starknet's. An actual
Perseverance backend will need a compatible Sierra version, builtin checks
and profile-specific key derivation. The emitter here writes Sierra 1.10.0.
Jezero's strict profile currently lists a maximum of 1.9.4.

### Assurance and limits

[Target.lean](Target.lean) checks how many dominated use blocks are covered
and proves the final operation is available for every subset of exposed
witnesses that remains live. Both branch encodings accept exactly the
original unsigned comparison on canonical inputs below 2^128. The local
cost gate requires a valid arithmetic plan and strict resource dominance
under its stated materialization bound. This does not establish an optimal
whole-function cost. Coverage counts blocks, regardless of branch frequency.

[translation.py](translation.py) checks the emitted CASM of both unary
examples with each of the two encodings. Lean establishes the result for
every byte, including existence and uniqueness of the output. Four damaged
hints fail decoding. Four syntactically valid return-value mutations fail the
proof. The frame model, decoder, source specifications and correspondence of
the planner to Rust remain trusted. The proof does not cover arbitrary Cairo,
the full VM, resource exhaustion, target version selection or hash functions.

The initial expanded test run failed on seven stale CASM snapshots. The
unchanged baseline failed on the same seven. [fixtures.py](fixtures.py)
independently regenerated all 17 outputs from the baseline Sierra files
and its starknet-sierra-compile with Python hints. Only seven differed.
Updating those fixtures required refreshing their dependent class hash
expectations. Commit cd5b86c85 isolates these data changes. Afterward
389 release tests and 86 debug lowering tests passed with one ignored
doctest. Formatting, Clippy and 22 challenge tests passed. The two-commit
export results/capabilities.mbox has SHA-256
0590b9d6b4f7f4c711f49a4e02b65af8b3c62eb0c7c2022d684abb3e720f3394.
Reapplying to a clean baseline reproduced tree
d0fc2d56a5f706a086ae375fc795ccccdf2be442.

### Reproduction

Use the same pinned Jezero snapshot as [the previous round](../partition/README.md)
and clean release builds in workspace/partition and workspace/capabilities.
Build starknet-compile on both and starknet-sierra-compile on partition
in addition to the usual challenge binaries. Review stored receipts with
`python3 rounds/capabilities/review.py`. For fresh receipts use the following
commands from the challenge root.

```sh
set -eu
out=$(mktemp -d "$PWD/results/capabilities.XXXXXX")
python3 rounds/capabilities/fixtures.py
for tree in partition capabilities; do
    for driver in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
    done
done
for driver in driver emit; do
    python3 rounds/flow/link.py workspace/capabilities workspace/be-$driver "$PWD/rounds/capabilities/$driver.rs"
done
for script in admission storage translation execution; do
    python3 rounds/capabilities/$script.py "$out/$script.json"
done
python3 rounds/partition/partition.py "$out/default.json" --application --baseline partition --candidate capabilities
python3 rounds/flow/signature.py "$out/sig.json" --baseline partition --candidate capabilities
python3 rounds/global/compile.py "$out/classes.json" --baseline partition --candidate capabilities
```
