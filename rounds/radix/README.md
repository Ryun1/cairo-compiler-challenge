# Typed products and radix arithmetic

The previous compiler is perf/packed-lanes at 036fcc751fa8a38ca131edaffebe04caa6687e53.
Before measurement, the u128 multiplication lowering issues a wide multiplication
hint, a linear verification token and a nine-range-check verifier even when inputs
were widened from u32 or u64 or were produced by division. Expect to remove the
hint and verifier together when multiplication is proved to fit one word. Use the
existing bounded multiply and a typed zero high word. The targeted use cases
include reconstructing four 32-bit words in SHRiNCS and computing a product of
independent runtime values. Keep both high and low outputs if needed. Require
exact core operations and an exclusive verification use, preserve all other
effects and panic payloads. Reject unknown or overflowing bounds. Keep the judge,
Cairo sources under test, tariff and VM unchanged.

Measure both signature suites, 87 existing Starknet and 738 active corelib tests,
class interface and size changes, and staking output. Use A/A and repeated ABBA
runner comparisons. Check exact product constraints, wide and overflowing controls,
and emitted instructions in Lean. Watch for size, specialization and gas changes.

## Cumulative comparison

After the first account run, rerun both validation suites and the ERC20
scaling experiment against f8bc09b8f. Expect the same account results as
the new candidate, with the original syscall counts. Expect preserved
transfer savings and unchanged reads. Keep adverse counter changes.

## Result

Compiler commit `c0aa387ee01e84c293d9b4f0400d6df2f17bc973` on
perf/radix-reuse. Replaying the local results/radix.mbox (SHA-256
`349256aef3cae976d35c71937572f5661f37988b793943273aa91e65f306b351`)
on 036fcc751 reproduced tree `bf1d10689126e55b780017573d0b0ef01a3fc87f`.
The release compiler suites passed 402 tests with one ignored. Formatting
and Clippy passed.

The lowering pass uses the existing bounded arithmetic planner. It only
replaces a core u128_guarantee_mul whose linear token has a single use in
a later core u128_mul_guarantee_verify in the same block. It checks both
operation identities, the scalar types, target support, the precise
product endpoints and the upper limit before committing the pair. The
result is a bounded multiplication, an upcast and a zero high word.
Downstream checked arithmetic can use the same typed result. The compiler
retains the full path when the proof fails, even if the high word appears
dead. No user annotations, new libfuncs, VM or account changes are needed.

All comparisons used A B B A order on an Apple M4 Max, 14 logical cores,
macOS 15.3.1, Rust 1.97.1, Lean 4.36.0 and one Rayon thread. The
[account runs](sig.json) and their [repeat](sig2.json) agreed byte for
byte. Validation includes setup, constructor, a single validation and the
assertion from Jezero 43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb. Counts
describe VM execution. Gas is the local runner estimate. No timing, fee,
admission or proof generation claim is made.

### Impact of this compiler change

| Validation | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| SHA-256 steps | 2,073,521 | 1,550,091 | 25.24% |
| SHA-256 range checks | 351,787 | 193,483 | 45.00% |
| SHA-256 estimated gas | 4,175,385,499 | 4,111,961,179 | 1.52% |
| BLAKE2s steps | 399,698 | 380,519 | 4.80% |
| BLAKE2s range checks | 67,977 | 61,587 | 9.40% |
| BLAKE2s estimated gas | 54,014,190 | 51,428,190 | 4.79% |

Both validation tests retained three execution-info calls, one storage
read and one storage write. SHA-256 still invoked 4,524 block syscalls.
Memory holes fell from 21,955 to 21,951 and from 12,945 to 11,105
respectively. Eight of 17 SHA-256 cases and 11 of 20 BLAKE2s cases saved
steps and gas. The only counter increases were two additional memory
holes each in verify_a_shallow_top_layer_signature (21,734 to 21,736)
and reject_an_altered_reference_signature (21,688 to 21,690) on SHA-256.

The [SHA-256 class](classes.json) shrank from 33,232 to 32,875 serialized
Sierra words and from 37,419 to 35,884 CASM words. BLAKE2s went from
33,031 to 32,801 and from 37,484 to 36,254 respectively. Both compiled
hashes changed. ABIs and ordered selectors matched. The other five
classes, the canonical [staking outputs](staking.json), counters across
[87 unmodified Starknet tests](one.json) and [738 active corelib
tests](core.json) were unchanged. Three corelib print tests stayed ignored.

### Cumulative impact

The [direct comparison](cumulative.json) against the earlier fork
`f8bc09b8fd32a6452fe9d41485df1f833f7223a9` includes prior passes.
That baseline already incorporates optimizations over upstream.

| Validation | VM steps | Range checks | Memory holes | Estimated gas |
| --- | ---: | ---: | ---: | ---: |
| SHA-256 | 3,125,359 → 1,550,091 | 506,513 → 193,483 | 207,924 → 21,951 | 4,340,622,515 → 4,111,961,179 |
| BLAKE2s | 462,057 → 380,519 | 82,814 → 61,587 | 16,443 → 11,105 | 61,744,950 → 51,428,190 |

[ERC20](scaling.json) at 0, 1, 2, 8, 64 and 256 transfers preserved
the earlier reduction from 350 to 322 steps and 256,360 to 245,040
estimated gas per additional nonzero transfer. All read workloads matched.

### What is verified

[Guarantee.lean](Guarantee.lean) proves that under exact bounds for the
product, the old verifier accepts exactly the low field product with
high word zero. It provides witnesses in the reverse direction and
proves equivalence for arbitrary continuations observing both words.
[Verifier.lean](Verifier.lean) connects that relation to the original
wide.cairo instruction stream using 17 cells, nine range checks and
field arithmetic. Lean checks all 28 non-hint lines including offsets.
The four hints only propose witnesses. Their correctness is never assumed.

[Programs.lean](Programs.lean) checks the replacements for wide.cairo,
widen.cairo and words.cairo on all typed inputs using the Lean
interpreter. [Translation validation](translation.json) checks the
listings against actual compiler output and exhibits counterexamples
for three mutated programs. The original verifier proof models fresh
range-check cells and observes the two returned integers. It abstracts
away the changed builtin pointer, gas, allocation and other resource
effects. The CASM semantics, correspondence to the source, typed SSA
evidence, compiler integration and the rest of the account remain
trusted. These proofs cover a rule and specific translations.

The [control](control.json) and [repeated focused executions](two.json)
include eleven fixtures of 64 Python-generated cases each plus three
expected panics. Four-word reconstruction dropped from 6,596 to 1,156
steps, from 870,700 to 115,500 estimated gas and from 1,920 to zero
range checks across 64 vectors. Partial conversion kept one range check
per vector. The unrestricted u128 multiply and the multiplier one above
the safe threshold kept identical CASM, including failure paths. A later
addition still produces its expected overflow even after its preceding
multiplication is simplified.

## Reproduction

Run `python3 rounds/radix/review.py` from the challenge root for saved
receipts and fresh Lean checks, and `python3 -m unittest discover -s tests`
for challenge tests. For fresh measurements use the flow setup with workspace/base,
workspace/previous at f8bc09b8f and the adjacent Jezero checkout from
rounds/affine. Use workspace/lanes and workspace/radix at A and B
respectively. The class drivers use the
pinned Jezero commit recorded in classes.json and sig.json.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in previous lanes radix; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    if [ "$tree" = previous ] && [ "$driver" != signature ]; then continue; fi
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/radix.XXXXXX")
python3 rounds/radix/bench_radix.py "$out/control.json" --baseline lanes --candidate lanes
python3 rounds/radix/bench_radix.py "$out/one.json" --baseline lanes --candidate radix --application
python3 rounds/radix/bench_radix.py "$out/two.json" --baseline lanes --candidate radix
python3 rounds/flow/core.py "$out/core.json" --baseline lanes --candidate radix
python3 rounds/flow/signature.py "$out/sig.json" --baseline lanes --candidate radix
python3 rounds/flow/signature.py "$out/sig2.json" --baseline lanes --candidate radix
python3 rounds/global/compile.py "$out/classes.json" --baseline lanes --candidate radix
python3 rounds/radix/translation.py "$out/translation.json"
python3 rounds/radix/consumer.py "$out/staking.json"
python3 rounds/flow/signature.py "$out/cumulative.json" --baseline previous --candidate radix
python3 rounds/flow/scaling.py "$out/scaling.json" --candidate radix
python3 rounds/radix/review.py "$out"
```
