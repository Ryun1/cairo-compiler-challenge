# Division chains in the CASM backend

Starting at c0aa387ee, compile the same Sierra with optional division
constraint sharing. Expect one fewer step, instruction word and range check
per eligible nonterminal division. Compare both complete SHRiNCS validation
suites on identical source in A B B A order with a same-build control. Check
all seven class artifacts and the actual arithmetic templates against Lean.
Expect unchanged Sierra, external interfaces and static gas charges. Changing
the tariff, default backend or historical class hashes is outside this
experiment. Require straight-line execution, exact limb and pointer flow,
a bounded dividend and a safe product of all divisors. Preserve four AP
cells per division and let normal compilation handle pointer and PC changes.
Watch for branch merges, changed builtin offsets, holes and unexpected costs.

Additional tests before the first candidate run include quotient and
remainder paths, mixed three-stage chains, a divisor product over the
safety cap and unrelated operands. Compare 64 independently calculated
inputs for each using ordinary Cairo, 87 Starknet tests and 738 active
corelib tests. A discarded intermediate can prevent sharing, and a
failure to inline an operation can reduce coverage.

## Control for an unexpected corelib cost

The byte-array SHA-256 corelib test changed both gas and memory holes.
This does not follow from sharing bounds alone. Run both binaries against
the same source path to check whether the change follows the checkout or
the executable. Keep this result separate from the account measurements.

Both binary swaps reproduced the original differences. The compiler
also invokes RunnableBuilder with gas tracking disabled to estimate
function sizes. Isolate this feedback with a third build selecting the
backend only on gas-checked final programs. Expect identical runner
charges on the affected SHA test if size estimation explains the change.
Use the same release flags, filter and corelib. Keep the class builder
identical to the experimental build.

## Measured outcome

Cairo commit `be2120f8b7bd8a43b1bab66cac445f1ef69fdca3` on
perf/division-chains exposes `compile_with_division_chains`. The release
patch in results/divfusion.mbox has SHA-256
`732eef6dec360552359ee709174c08f09aaad4175c9418324c79b2bc687d79fc`.
Applying it to c0aa387ee reproduced tree
`0e0eb6aa909a271e6ce00c87e3d631aaa8c29e9f`. The separate
[benchmark adapter](consumer.patch) selects the new API for the class
and runnable builders, yielding tree 7a718e1a45852593562b03d701809c5798102298.
The compiler's standard entry point retains the original policy.

The reverse scan follows one required variable and buffer through
duplication, widening, drop and immediate constants. It resets at jumps
and alternate entries and checks every divisor product against 2^122.
Emitting the shorter sequence before annotation propagation lets the
compiler update builtin references, debug offsets and relocations. If
normal compilation fails with the plan, the backend retries the standard
path. Each removed instruction and range check remains charged in Sierra.

On an Apple M4 Max, macOS 15.3.1, Rust 1.97.1 and Lean 4.36.0, the
[control](control.json) was stable. The two full account comparisons
[one](one.json) and [two](two.json) agreed byte for byte. These tests
include setup, constructor, one validation and the assertion, with the
same pinned Jezero inputs as the [radix comparison](../radix/README.md).

| Validation | A | B | B | A | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| SHA-256 steps | 1,550,091 | 1,536,510 | 1,536,510 | 1,550,091 | 0.88% |
| SHA-256 range checks | 193,483 | 179,902 | 179,902 | 193,483 | 7.02% |
| BLAKE2s steps | 380,519 | 377,979 | 377,979 | 380,519 | 0.67% |
| BLAKE2s range checks | 61,587 | 59,047 | 59,047 | 61,587 | 4.12% |

18 of the 37 tests improved, with identical estimated gas, holes, other
builtins and syscall counts across all cases. The [class runs](classes.json)
reduced SHA-256 CASM by 45 words and BLAKE2s by 40. Their compiled hashes
changed. Five other class records matched. All seven canonical serialized
Sierra inputs matched the previous inventory, including ABI and selectors.
The [fixtures](fixtures.json) saved 64 checks each on quotient and
remainder routes and 128 on the mixed triple. The independent and large
product controls and all 87 existing Starknet tests were unchanged.

### Separating compiler selection from runtime work

[Corelib](core.json) passed all 738 active tests with three print tests
ignored. Nine cases saved matching steps and range checks. One additional
test, test_sha256_byte_array, also changed gas and holes. Swapping both
binaries across the two checkout paths [reproduced](same_root.json) the
result. The [third adapter](estimator.patch) restores the canonical backend
for unmetered compilation including estimate_code_size. Its [focused
run](isolated.json) isolates the effect of final code generation.

| SHA-256 corelib | Steps | Checks | Holes | Estimated gas |
| --- | ---: | ---: | ---: | ---: |
| Original | 143,380 | 21,970 | 60,581 | 52,934,640 |
| Final code only | 143,366 | 21,956 | 60,581 | 52,934,640 |
| Including unmetered compilation | 143,021 | 21,932 | 60,386 | 52,896,450 |

Only 14 saved checks and steps persist under the final-code control.
The remainder depends on feedback through unmetered compilation.
No specific inlining decision was traced. All 37 [account test results](isolated_sig.json)
matched the fully enabled adapter across the two policies.

### Assurance

[Backend.lean](Backend.lean) proves the product cap sufficient for all
suffixes and connects both short instruction routes to the chain proof.
[The checker](validate_backend.py) verified 256 standard and 85 shortened
divisions, all physical links, pointer increments, AP changes, immediates
and hint operands. Lean rejected 646 corruptions of the shorter templates.
The first generated check referenced a name before its definition. Moving
all site declarations before link checks fixed this. Fresh rebuilds in
both orders agreed with the [receipt](receipt.json).

The scope is typed arithmetic with fresh builtin cells, assuming the
extractor, control-flow scan, CASM model and debug metadata. This does
not verify the compiler, global memory layout or gas implementation.
No network admission, fee, wall-time or proof-generation result is implied.
The opt-in path changes historical hashes and needs a separate target policy
and review before it can be deployed.

### Replay

Use the [radix setup](../radix/README.md). Create workspace/divfusion
at be2120f8b and workspace/divapps at that commit plus consumer.patch.
Create workspace/divonly at the latter plus estimator.patch. Commit both
adapters locally for the bench tool. The patch files are benchmark tools
only. The release compiler tests passed 27 cases. Formatting and Clippy
passed for the backend and the two benchmark caller crates.

```sh
python3 rounds/chains/review.py
python3 rounds/chains/validate_backend.py --rebuild
out=$(mktemp -d "$PWD/results/chains.XXXXXX")
for tree in divapps divonly; do
    for tool in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$tool $tool.rs
    done
done
for pair in control:radix one:divapps two:divapps isolated_sig:divonly; do
    python3 rounds/flow/signature.py "$out/${pair%:*}.json" --baseline radix --candidate "${pair#*:}"
done
python3 rounds/global/compile.py "$out/classes.json" --baseline radix --candidate divapps
python3 rounds/chains/fixtures.py "$out/fixtures.json" --baseline radix --candidate divapps --application
python3 rounds/flow/core.py "$out/core.json" --baseline radix --candidate divapps
python3 rounds/chains/same_root.py "$out/same_root.json"
(cd workspace/divonly && RAYON_NUM_THREADS=1 NO_COLOR=1 target/release/cairo-test --print-resource-usage -f test_sha256_byte_array corelib)
```
