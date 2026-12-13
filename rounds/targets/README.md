# Selecting a representation policy under deployment limits

The first interprocedural run (0d0d2535967b47126928469f66a52ace4ea91502)
increased the mixed recursive class from 716 to 794 CASM words, and the
mixed packet contract from 402 to 491 Sierra words. Keep the ordinary
single-pass mode and add an explicit size-conscious mode in cairo-lang-starknet.
Compare the same input and semantic database with and without call-range
specialization. Validate actual emitted classes, preserve their ABI and ordered
selectors, and use both Sierra and CASM words. Strictly improve one with
no increase to the other when both fit. If a configured limit excludes one
candidate, choose the other if eligible. Reject both if neither fits.

Hypothesis before the run: retain the narrow class gains and recover the
wide mixed classes. Check all eight fixture variants and the seven existing
class fixtures, both admissibility boundaries, and the general selection
rule in Lean. Record additional build cost separately. This is an opt-in
search over two policies. No change to the VM, on-chain rules or judge.

## What shipped

On perf/class-costs, the CLI accepts the following additional options.

```sh
starknet-compile --optimize-class-size path/to/project
starknet-compile --max-sierra-words 402 --max-casm-words 842 path/to/project
```

Either limit implies size-aware compilation. They bound the serialized
Sierra program and the CASM bytecode respectively. They exclude debug info,
metadata and ABI. The limits apply to the selected result and do not cap
the memory used while comparing alternatives. The library entry point is
`cairo_lang_starknet::compile::size::compile_for_size` and takes a configured
RootDatabaseBuilder. The normal path remains single-pass. Both alternatives
must compile and pass the selected libfunc checks. Interface mismatches fail
closed. The transformation does not change the network or the class format.

| Contract | Single pass, Sierra / CASM | Size comparison, Sierra / CASM |
|---|---:|---:|
| Mixed recursion | 392 / 794 | 359 / 716 |
| Mixed pairwise sums | 491 / 838 | 402 / 842 |
| Narrow pairwise sums | 333 / 309 | 333 / 309 |
| Narrow recursion | 294 / 398 | 294 / 398 |
| Generated loop | 302 / 409 | 302 / 409 |

On the sums tradeoff the default size comparison selects the original wide
policy, saving 89 Sierra words and spending four CASM words relative to the
runtime policy. Explicit limits of 491 and 838 select the specialized policy.
A combination of 402 and 838 rejects both. All 14 [boundary cases](limits.json)
produced their expected results, including seven rejections with no output file.
All seven existing classes matched on compiled hashes, sizes, selector lists,
compatibility and ABI. The eight constructed classes matched selections
computed from the separate builds in [the call experiment](../calls/README.md).

### Cost and evidence

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0,
one Rayon thread. One control and two ABBA comparisons. The total time
for a sequence of 15 class builds had median 2,926 ms in the single pass
and 3,765 ms with the initial search (+28.7%). Timed from database build
through class selection, including internal CASM measurement for the search.
Excludes process startup, post-selection validation by the observer, output
formatting and disk writes. This measures the extra compilation cost of the
optional policy. It does not compare execution costs or a full Scarb build.

[Policy.lean](Policy.lean) checks feasibility, detection of impossible
limits and Pareto minimality for arbitrary pairs of sizes. It assumes valid
class measurements and interfaces. It does not prove the measurement code
or global optimality beyond the candidates. The Rust tests also exercise
the actual compiler and the final class under a tight limit.

Compiler commit `e22a1bb7456cc8a74e1e4ea9244b1e116e3b55a1`.
Before this change, 11 inherited pairs of contract snapshots required
synchronization, kept separately at `ad05a462e`. The [independent check](snapshots.json)
matched all 20 generated JSON files byte-for-byte to the pre-specialization
3032f7e9b compiler. The original ABI and selector order were retained.
All 328 release tests in lowering, Sierra generation, Starknet, tests and
the CLI passed after synchronization. Formatting and Clippy passed.
Reapplying the two-commit export results/class-costs.mbox with SHA-256
`6915af78a805972fae8e738be2aad9708a27707fc7bfd470b27619df7cc82a52`
to 0d0d25359 in a clean clone yielded tree
`28b33b0a1535e8e370cbe2a54a1b960ce78ff50a`. Omit the flags to disable
the search or select the earlier toolchain and matching artifacts to roll back.

## Reproduction

Check the data with `python3 rounds/targets/review.py`. To record new data use
the [call experiment setup](../calls/README.md), plus workspace/targets at
the commit above. Run from the challenge root.

```sh
set -eu
out=$(mktemp -d results/targets.XXXXXX)
(cd workspace/global && cargo build --release --locked -p starknet-compile)
python3 rounds/targets/driver.py
python3 rounds/targets/snapshots.py "$out/snapshots.json"
python3 rounds/targets/run.py "$out/control.json" --control
for pass in one two; do
    python3 rounds/targets/run.py "$out/$pass.json"
done
python3 rounds/targets/limits.py "$out/limits.json"
```
