# Narrow guarded runtime divisors

Baseline perf/proof-elision 4126d91190b77c44152abbc2f437aa4fd0dfb0ed.
Before measuring, test the hypothesis that one-word SSA witnesses for
both u256 operands allow replacing a single-use nonzero guard and the
following wide division and verifier with an equivalent u128 guard
and u128 division. Expect cheaper variable-ratio arithmetic and pricing
as well as preserved division-by-zero and externally observable side
effects. Check successful and panicking inputs separately. Reject mixed
high limbs, shared nonzero witnesses, noncanonical externs, unsafe
ordering and unsupported targets. Exercise both limbs, boundaries and
near misses against independent integer expectations. Use a same-build
control and two ABBA release comparisons, then inspect generated code
and verify semantics with Lean. No changes to Cairo gas or VM rules.

## Result

Compiler commit `9e38028fa587e0ca27f17c281028d4b4e1998f3a` replayed on the
baseline to tree `d75082c041cbb82011e5c8e7885f7254ae28cd69`.
All 92 lowering and 12 compiler tests, scoped Clippy and formatting
passed. The guard's nonzero variable must have exactly one usage in
the matching arm by the exact wide division. Both operands require
typed u128 witnesses and exact zero upper limbs. Only a paired,
later verifier in that block consuming the token once is eligible.
The compiler changes the guard after the division and verifier have
both been replaced. It keeps both destinations and evaluation order.
The target now exposes a public `u128_is_zero` flag. Explicit target
initializers need this field. Disabling either that operation or
`u128_safe_divmod` restores the wide path.

The machine was an Apple M4 Max with 14 logical cores running macOS
15.3.1, Rust 1.97.1 and Lean 4.36.0. Release counters used one Rayon
thread. The A/A run was stable, and both ABBA receipts agreed exactly.
11 of 36 cases used fewer steps and less estimated gas. The remaining
25 cases and the separate 59 language and 87 Starknet tests were
unchanged. These are constructed examples with setup and assertions.
Gas estimates do not measure transaction fees or proof performance.

| Workload | VM steps | Range checks | Estimated gas | Memory holes |
| --- | ---: | ---: | ---: | ---: |
| 96 variable ratios with checked u256 accumulation | 8,568 → 3,873 | 1,727 → 576 | 999,640 → 429,410 | 286 → 190 |
| 40 division and remainder chains | 4,712 → 1,493 | 1,200 → 320 | 571,100 → 178,300 | 1 → 81 |
| Zero denominator after two successful iterations | 218 → 125 | 35 → 12 | 34,250 → 17,370 | 4 → 2 |
| Division returning an Option | 165 → 78 | 30 → 8 | 24,950 → 9,740 | 37 → 8 |

The extra 80 holes in the chain case are a real tradeoff. This is the
only increasing counter. The paired quotient/remainder example still
issues two u128 divisions for identical operands. Reuse across guards
is a separate optimization.

`Guard.lean` proves the equivalence of the two branch relations for any
observation of the zero arm or returned pair, assuming the arithmetic
specification in `../Elision.lean`. It rejects an example with a discarded
high bit. It does not verify Rust or the actual Sierra-to-CASM compiler.
The release Sierra files independently show the guard, selected division
and absence of redundant verifiers for positive examples. The wide
control retains its verifier. Their public signatures agree.

## Reproduce from the challenge root

Use clean trees at the commits above with release binaries in
`workspace/elision` and `workspace/elisionrun/runtime`. For fresh
measurements choose unused output paths.

```sh
python3 rounds/elision/runtime/review_runtime.py --rebuild
python3 rounds/elision/runtime/bench_runtime.py workspace/aa-new.json --baseline elision --candidate elision
for name in first second; do
  python3 rounds/elision/runtime/bench_runtime.py workspace/"$name"-new.json \
    --baseline elision --candidate elisionrun/runtime
done
python3 rounds/language/examples.py workspace/language-new.json --application \
    --baseline elision --candidate elisionrun/runtime
```
