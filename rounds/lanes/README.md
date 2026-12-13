# Packing independent byte permutations

Baseline perf/return-ranges at 2ffdb73ccf5ebe2a3b49bfd6d74fc66475a25b7e.
Before measurement, expect to cut the bitwise builtin cost of reversing
separate zero-extended words. Pack two witnessed inputs below 2^64 into
one u128, use the existing byte reversal once and split the result via
one bounded division. Preserve both original quotients in order and both
zero remainders. Require same-block independent inputs, no raw reverse
uses elsewhere and target support for the required bounded operations.
Keep other calls, memory writes and failure behavior in their original
order. Avoid introducing VM operations or changing the judge.

Test both wide and narrow consumers, odd batches, shared and dependent
values, and wrong divisors. Verify packing mathematically and check the
actual emitted arithmetic in Lean. Compare release A/A and interleaved
ABBA including Jezero SHRiNCS SHA-256 and BLAKE2s, corelib and Starknet,
contract classes and staking. Expect fewer steps and bitwise instances
on the SHA-256 frame path if its eight conversions inline. Expect no
change on ERC20. Watch for code size and additional temporary costs.

## Campaign comparison

After observing the marginal validation results, repeat both signature
suites against the original application campaign baseline f8bc09b8f.
Expect the same rows as the earlier flow baseline and the new lane
candidate, with unchanged syscall counts. This comparison excludes the
first improvements already present in f8bc09b8f.

Repeat the original six batch sizes against f8bc09b8f as well. Expect
marginal nonzero transfer savings and unchanged repeated balance reads
from the previous application campaign.

## Findings

Compiler candidate `036fcc751fa8a38ca131edaffebe04caa6687e53` on
perf/packed-lanes. The local export in results/lanes.mbox has SHA-256
`115c9260be317064e9d0c881c49b9007b5b9a605ed429b40690079803bb08205`.
Replaying it on the preceding compiler produced the same tree
`f17b042a4f659992ec44c128ead182603ffbca29`.

All runner comparisons interleaved release builds in A B B A order
on an Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1 and
Lean 4.36.0 with one Rayon thread. Results below are deterministic
resource counts. Estimated gas includes runner setup and assertions.
There are no network fee, admission, wall-time or prover measurements.

### What changed for existing Cairo code

The SHA-256 frame builder widens each of eight u64 words, reverses the
bytes, divides by 2^64, and splits the quotient into two u32 values.
With two independent inputs x and y, the compiler now builds
`x + y * 2^64` and reverses that single u128. The upper half holds the
first result and the lower half holds the second. The same transformation
works on smaller unsigned inputs and multiple uses of an argument.

The pass runs after parameter trimming and before implicit arguments are
added. Def-use analysis rejects dependencies, other uses of the raw
permutation, and splits outside the block. The second source must
already be available at the first reversal. The shared bounded arithmetic
planner checks the operations, interval endpoints and capability policy.
The original two remainders are restored as typed zeros. No VM, corelib,
account source, signature, protocol, price or judge change was required.

[Two](sig.json) [comparisons](sig2.json) agreed byte for byte for Jezero
`43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb`. The validation test covers
setup, constructor, one account validation and the assertion. Across 17
SHA-256 tests, eight improved and nine stayed unchanged. The 20 BLAKE2s
cases stayed unchanged. No measured resource counter increased.

| SHA-256 validation | Before this pass | After | Reduction |
| --- | ---: | ---: | ---: |
| VM steps | 2,335,913 | 2,073,521 | 11.23% |
| Bitwise instances | 110,214 | 74,022 | 32.84% |
| Range checks | 378,931 | 351,787 | 7.16% |
| Memory holes | 21,955 | 21,955 | 0% |
| Estimated gas | 4,224,624,715 | 4,175,385,499 | 1.17% |

The call still uses 4,524 SHA-256 block syscalls, three execution-info
calls, one storage read and one write. The arithmetic savings correspond
to 9,048 packed pairs, each saving 29 steps, four bitwise instances,
three range checks and 5,442 gas units. The SHA-256 test program grew
from 38,858 to 38,890 Sierra statements. The [account class](classes.json)
grew from 33,213 to 33,232 serialized Sierra words and shrank from 37,575
to 37,419 CASM words. Its compiled hash changed. Its ABI and ordered
selectors stayed the same. All six other class records and the canonical
[staking](staking.json) Sierra and CASM digests matched their controls.

### Cumulative application comparison

The [full rerun](cumulative.json) compares the current compiler directly
to the earlier fork `f8bc09b8fd32a6452fe9d41485df1f833f7223a9`.
These results include earlier passes. The baseline already includes
several optimizations and is distinct from the pinned upstream revision.

| Validation | Steps | Range checks | Memory holes | Estimated gas |
| --- | ---: | ---: | ---: | ---: |
| SHA-256 | 3,125,359 → 2,073,521 | 506,513 → 351,787 | 207,924 → 21,955 | 4,340,622,515 → 4,175,385,499 |
| BLAKE2s | 462,057 → 399,698 | 82,814 → 67,977 | 16,443 → 12,945 | 61,744,950 → 54,014,190 |

[ERC20 scaling](scaling.json) covered 0, 1, 2, 8, 64 and 256 calls.
Every adjacent interval saved 28 of 350 steps and 11,320 of 256,360
estimated gas per additional nonzero transfer. Pedersen calls fell from
four to two, preserving four storage reads, four writes and one event.
All balance read workloads stayed unchanged. Across the [87 unmodified
Starknet tests](payments.json) 17 improved and 70 stayed unchanged.
Totals fell from 178,357 to 170,197 steps and from 66,304,084 to
65,272,564 estimated gas. One ByteArray test saved 6,396 of those 8,160
steps. The five extra payment and key tests are excluded from those totals.

### Assurance and limitations

[Lanes.lean](Lanes.lean) proves the bitwise AND masks and four arithmetic
stages permute 16 bytes in the Cairo field. It checks the final field
inverse, covers every pair of u64 inputs, and proves existence and
uniqueness for arbitrary quotient and remainder witnesses under the
emitted field and range constraints. It does not assume correct divmod
hints. [Listing.lean](Listing.lean) renders a closed template for
paired.cairo. Lean checks equality with the complete 41-line candidate
CASM and inequality with eight mutations of input, mask, shift, inverse,
hint, bound, equality and return operands. The mapping of template to
arithmetic, the source specification, builtin semantics, VM and Rust
integration remain trusted. There is no full account proof or general
compiler verification. Gas exhaustion is outside the arithmetic proof.

The nine focused tests cover 96 independent Python-generated vectors each.
They include both extremes, each single bit, asymmetric bytes and seeded
random inputs. Five cases saved one reversal and one division per vector,
including mixed widths, repeated inputs and ordered array writes.
Exposed raw outputs, dependencies, wide inputs and a changed divisor
retained identical counters. The same-build control and the repeated
comparisons check stability. The complete corelib and Starknet suites
are compared independently of these constructed workloads.

## Reproduction

Run `python3 rounds/lanes/review.py` from the challenge root for saved
receipts and fresh Lean checks, and `python3 -m unittest discover -s tests`
for challenge tests. For fresh measurements use the flow setup with workspace/base,
workspace/previous at f8bc09b8f and the adjacent Jezero checkout from
rounds/affine. Use workspace/returns and workspace/lanes at A and B
respectively. The class drivers use the
pinned Jezero commit recorded in classes.json and sig.json.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in previous returns lanes; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    if [ "$tree" = previous ] && [ "$driver" != signature ]; then continue; fi
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/lanes.XXXXXX")
python3 rounds/lanes/bench_lanes.py "$out/control.json" --baseline returns --candidate returns
python3 rounds/lanes/bench_lanes.py "$out/one.json" --baseline returns --candidate lanes --application
python3 rounds/lanes/bench_lanes.py "$out/two.json" --baseline returns --candidate lanes
python3 rounds/flow/core.py "$out/core.json" --baseline returns --candidate lanes
python3 rounds/flow/signature.py "$out/sig.json" --baseline returns --candidate lanes
python3 rounds/flow/signature.py "$out/sig2.json" --baseline returns --candidate lanes
python3 rounds/global/compile.py "$out/classes.json" --baseline returns --candidate lanes
python3 rounds/lanes/translation.py "$out/translation.json"
python3 rounds/lanes/consumer.py "$out/staking.json"
python3 rounds/flow/signature.py "$out/cumulative.json" --baseline previous --candidate lanes
python3 rounds/flow/scaling.py "$out/scaling.json" --candidate lanes
python3 rounds/flow/payments.py "$out/payments.json" --baseline previous --candidate lanes
python3 rounds/lanes/review.py "$out"
```
