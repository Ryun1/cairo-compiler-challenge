# Elide redundant wide integer verification

Baseline perf/reuse-outputs fbf9cda8207660f167c57b81429b8d4ded5a5fe5.
Hypothesis before measuring: a u256 dividend built with high limb zero and
a positive one-word divisor permit a single-word quotient and remainder
instead of a wide division and its multiplication guarantee verifier.
Look for exact typed witnesses in lowered code. Require direct use of any
removed linear token by its paired verification and preserve the evaluation
order of observable operations, carry, panic payloads and zero-divisor
behavior. Fall back when the proof cannot be established. Do not introduce
new instructions, change tariffs or modify the core library.

Expect fewer steps and range checks in ordinary integer conversion, rounded
pricing, currency and fee examples. Compare paired ABBA release runner
counters including holes and estimated gas on independent boundary values
and wide negative controls. Check the emitted code, a Lean arithmetic model,
and examples representative of the language. No proof throughput claim.

Inspection of the prior Sierra also reveals two zero-factor cross products
in u256 multiplication of ordinary one-word inputs. Include a zero-product
guard for the same-block token pair and expect both limbs to become zero
without any multiplication or verification. Require a canonical u128
zero and exact core identities. Use the same shape and exclusivity checks
as the existing bounded-product lowering. Preserve arbitrary high limbs
and both inputs when either proof fails.

## Static results

Candidate perf/proof-elision at `4126d91190b77c44152abbc2f437aa4fd0dfb0ed`.
The compiler patch replayed on the baseline to the original tree
`19dd5c34e668ed55c4d8c6800f24e55b7cf8de55`. Formatting and scoped
Clippy passed, as did 92 lowering tests and 11 compiler tests. A test
switches target capabilities to force bounded, one-word and wide division
on the same database and checks restoration. The new public target field
`u128_div_rem` requires callers constructing a target from scratch to
specify support. The existing constructor recognizes the Sierra libfunc
`u128_safe_divmod`.

For a u256 built from a u128 and a zero upper limb, the compiler observes
the typed low limb. A positive divisor with a nonzero high limb exceeds
the dividend and yields (0, x). Dividing by one yields (x, 0). For the
remaining literals the compiler uses u128 division, allowing the existing
bounded rule to specialize small constants. The same-block, single-use
verifier is removed with its paired producer in every case. A multiplication
by zero also has two known zero output limbs. The earlier multi-result
reuse optimization can now share the quotient and remainder computation.
A dynamic divisor and an unrestricted or merged high limb stay wide.

The release measurements used one Rayon thread, Apple M4 Max with 14
logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0. Both A B B A
comparisons agreed exactly. The same-build control was stable. Results
include test setup and assertions. Python computes the reference products,
quotients and remainders independently. These workloads are constructed
examples. Gas is a local estimate. No network fee, proof time or build
latency was measured.

| Exercise | Steps A → B | Range checks A → B | Estimated gas A → B |
| --- | ---: | ---: | ---: |
| 96 prices, fixed-point scale 10,000 and a checked u256 sum | 8,280 → 3,009 | 1,727 → 480 | 961,240 → 336,290 |
| Eight boundary pairs of quotient and remainder with divisor 10,000 | 975 → 207 | 240 → 24 | 115,800 → 22,280 |
| Five scaled u128-by-u128 products | 821 → 496 | 220 → 120 | 98,200 → 58,200 |
| Five splits with a divisor of 2^128 | 583 → 83 | 150 → 0 | 71,700 → 8,200 |
| Ordered logging around quotient and remainder | 249 → 159 | 34 → 7 | 27,380 → 16,290 |

17 of 23 cases improved and none increased any counter. All 59 language
examples and 87 compiler Starknet tests had unchanged counters. The
independent FeeBook fixture compiled to 391 Sierra words from 438 and
741 CASM words from 1,041, preserving the public ABI, three external
selectors and compatibility check. The compiled class hash changed.

[Mathematical proof](Elision.lean) establishes the quotient and remainder
as the unique pair satisfying wide Euclidean semantics, including both
high limbs and the large-divisor case. The zero-product theorem covers
either operand order. The [class check](check_fees.py) reuses the existing
division decoder and proofs on both emitted bounded sites. It checks
their actual CASM words, type ranges, hints, input and output references
and range-check updates and rejects 402 distinct mutations. Rebuilding
reproduced both samples and extracted sites. The proof assumes canonical
unsigned inputs. It does not prove the Rust matcher, the old u256
implementation, all surrounding code, or the full u128 backend.

## Reproduction

Use the [flow setup](../flow/REPLAY.md) with workspace/outputs and
workspace/elision at the pinned commits. The existing class driver is
required on the baseline. Keep the two candidate drivers and temporary
files in workspace/elisionrun. The first command below reviews retained
evidence without invoking Cargo.

```sh
python3 rounds/elision/review.py
out=$(mktemp -d "$PWD/results/elision.XXXXXX")
python3 rounds/flow/link.py workspace/outputs workspace/outputs-classes classes.rs
python3 rounds/elision/check_fees.py --build --rebuild
for pair in control:outputs one:elision two:elision; do
    python3 rounds/elision/examples.py "$out/${pair%:*}.json" --baseline outputs --candidate "${pair#*:}"
done
python3 rounds/language/examples.py "$out/language.json" --baseline outputs --candidate elision --application
```
