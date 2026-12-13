# Checked arithmetic and representation selection

Baseline is perf/budget 0068638b66b764fbbace91b2090c4d75f74df4ce. The experiment
changes cairo-lang-lowering only. The existing judge and corelib stay fixed.
Before running the candidate, the hypothesis is that recovering narrow SSA
witnesses and singleton literals for checked unsigned addition and subtraction
can eliminate overflow paths, range checks and subsequent narrowing checks.
Use existing bounded Sierra operations only. Keep the success arm's type and
all effects. Reject a proposal unless interval inclusion, exact endpoints,
operation identity and target eligibility all check. Checked arithmetic that
can overflow must retain both arms. In particular, a variable with a narrow
test value and a wide legal type is not evidence of a narrower range.

Measure VM steps, gas estimates, range checks, holes and other counters on
idiomatic widening, arithmetic chains, subtraction, downcasts, mixed div/rem,
and negative controls including overflow. Compare real corelib, Starknet and
Jezero SHRiNCS tests. Retain regressions. Check selected CASM against the
arithmetic model with independent Lean proofs. Use ABBA and repeat. No network,
whole-compiler verification, proving time or global optimality claims.

## Product fusion experiment

Add a candidate for unsigned wide multiplication followed by a checked downcast.
The two input intervals must establish both exact product endpoints and prove
the downcast total. Retain the original wide value for other consumers. Keep
the typed product for the next arithmetic operation. Do not materialize a
bounded product where the downcast still has a failure path. Test byte packing,
maximum products, partial casts, nonconstant inputs and earlier controls. Compare
with 0068638b6 on the same host and compare overlapping cases with b8927d6d0.
A successful rewrite should remove at least one range check. Assess spill
costs, generated code, real workload effects and failure cases separately.

## Results on the first two compiler revisions

All deltas are relative to the previous application fork at
`0068638b66b764fbbace91b2090c4d75f74df4ce`. The first pass at
`b8927d6d0a690990b2603bf36985d92e7f6e9253` chooses bounded addition
and subtraction. The second at `de542b264538ae2996a6a6c55018236f67d5374c`
adds products and preserves the typed witness through a successful downcast.
Both passes require existing Sierra operations. No new runtime or contract
code is required. The cost model compares successful local paths using steps
and range checks. It cannot predict all stack spills, final code size or fees.

ABBA on an Apple M4 Max with 14 logical cores, macOS 15.3.1, Rust 1.97.1
and Lean 4.36.0. The repeated arithmetic, product and signature runs agree
byte for byte. Each arm also reproduced its counters within the class and
corelib comparisons. These are test runner counts under concurrent load.
No wall-time or proving throughput conclusions follow.

| Test | Baseline steps | Add/sub | With products | Baseline → final estimated gas |
|---|---:|---:|---:|---:|
| SHRiNCS SHA-256 reference account | 2,387,060 | 2,386,679 | 2,338,920 | 4,230,922,835 → 4,224,980,885 |
| SHRiNCS BLAKE2s reference account | 424,435 | 424,049 | 420,573 | 57,250,140 → 56,775,640 |
| Starknet Keccak byte array | 3,551 | 3,542 | 3,542 | 1,035,571 → 1,034,461 |
| Corelib ByteArray index view | 1,880 | 1,727 | 1,727 | 217,550 → 198,370 |
| Corelib BLAKE2s | 3,625 | unchanged | 3,433 | 445,248 → 422,688 |
| Widen, add, subtract and narrow | 76 | 38 | 38 | 10,000 → 3,700 |
| Pack six byte pairs | 154 | unmeasured | 82 | 21,960 → 8,100 |
| Preserve wide product and narrow it, 37 inputs per width | 1,440 | unmeasured | 848 | 184,970 → 84,700 |

The first five rows cover unmodified application and library tests. The remaining rows
exercise the mechanisms directly and include the assertions. Only one of
87 Starknet tests improved. The other 86 were unchanged, including ERC20.
Of 738 active corelib tests, 14 improved and 724 were unchanged. Three existing
printing tests remained ignored. No measured counter rose in these suites.
The deployed-class compile check preserved all seven ABIs and selector lists.
SHA-256 bytecode fell from 40,371 to 39,380 words. BLAKE2s fell from 40,354
to 39,592, but Sierra grew from 33,521 to 33,534 felts. Both compiled account
hashes changed. The other five class hashes stayed identical. Consumers that
pin artifacts must retain the matching compiler and class version.

The 37 account tests include setup, construction, validation and assertions.
23 improved and 14 were unchanged. On the reference tests SHA-256 saved
16,000 range checks and BLAKE2s saved 1,156. SHA-256 still issued all 4,524
block syscalls. The 2.02% step improvement translated to 0.14% less estimated
gas. No account admission or live fee claim follows from this result.

Early folding lost typed evidence after one or two operations in a chain.
The implemented pass runs on the post-forwarding SSA representation. Its
negative tests include wide incoming branches and casts that may fail. The
first product harness used deprecated integer internals and was rejected
by the baseline. Both measured arms use the public WideMul trait instead.
Six stale example snapshots produced identical diffs on the baseline and the
first candidate. A separate commit records those inherited changes. The final
release test runs passed 81 lowering, 74 Sierra generator, 47 end-to-end and
65 example tests. One pre-existing doc test was ignored. Formatting and Clippy
passed. The unmodified upstream screen in screen.json is a single core-only
comparison with 5972a12ed and includes all earlier fork changes.

## Assurance and replay

[Arithmetic.lean](Arithmetic.lean) checks signedness exclusions via natural
inputs, exact endpoints and the arithmetic constraints for arbitrary output
witnesses. [Product.lean](Product.lean) proves the division-based product
certificate and totality of the selected narrowing. [Composition.lean](Composition.lean)
proves that any certified pure expression of the modeled operations, casts
and branches returns its source value within its claimed range. The branch
condition and leaf values are inputs to that model. It does not infer or
prove their origin in the actual compiler.

[translate.py](translate.py) decodes three complete compiled programs and
checks instruction round-tripping and return values in Lean. Modified
operands and constants must fail the semantic check. [product.py](product.py)
matches the fourth full program against a checked pack template and rejects
two mutations. This assumes the reviewed CASM fragment semantics, including
the representation of the success result and frame layout. The mapping
from Cairo fixtures to mathematical specifications is manual. The Rust
implementation, generic control flow, failure payloads, gas accounting and
arbitrary CASM are outside the theorems.

Run from the challenge root using the toolchains in the main README. To check
the committed receipts without rebuilding, run the following commands.

```sh
python3 -m unittest discover -s tests
python3 rounds/proof/review.py
python3 challenge.py report rounds/proof/screen.json
```

For fresh recordings, use a clean baseline checkout in workspace/refine and
the candidate in workspace/proof. Keep workspace/base at the upstream pin.
Use the sibling Jezero checkout with commit 43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb
available. The linker builds both release toolchains with the same dependencies.
Use a new output directory for each comparison.

```sh
set -eu
out=$(mktemp -d results/arithmetic.XXXXXX)
for t in refine proof; do
    for driver in signature classes; do
        python3 rounds/flow/link.py workspace/$t workspace/$t-$driver $driver.rs
    done
done
python3 rounds/proof/run.py "$out/control.json" --candidate refine
python3 rounds/proof/translate.py "$out/checked.json"
for pass in one two; do
    python3 rounds/proof/run.py "$out/$pass.json"
    python3 rounds/proof/product.py "$out/pack-$pass.json"
    python3 rounds/flow/signature.py "$out/sig-$pass.json" --baseline refine --candidate proof
done
python3 rounds/flow/core.py "$out/core.json" --baseline refine --candidate proof
python3 rounds/proof/contract.py "$out/classes.json"
python3 challenge.py bench --candidate workspace/proof --core-only --out "$out/screen.json"
```

For the earlier revision omit the product and class commands. The compiler
tree for the product revision is `91f37847a3787a8906c8933c33c1785dd866621e`.
The local three-commit export in results/proof-product.mbox has SHA-256
`11e4bac41e5beb548e0d7e44a7f4aca563659ec227979e2c05d0701896c9966e`.
The bundle requires the baseline commit. Roll back by selecting the baseline
toolchain and its matching artifacts.
