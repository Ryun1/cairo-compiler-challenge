# Delayed overflow on pure span sums

## Prior claim and boundary

For the reduction experiment derived from compiler `cf0b47df8`, test
the hypothesis that an unsigned checked sum can accumulate in a single
field cell and check its width once at the end. Keep the first checked
addition in place. The copied loop must be a pure reduction with no
additional live observations. Require nonnegative inputs bounded by
the accumulator width, a fixed typed span of readable cells, no other
panic, and sufficient gas and resources on both executions.

Do not rely solely on the Sierra result type for `array_len`. Check the
proposed one-cell pointer-difference bound via a separate verified
conversion before taking the fast path. Above the bound the candidate
must use the existing checked path. Prove the relevant integer and
field inequalities, the relation between remaining length and successful
pops, and sameness of value or panic on eligible executions. Challenge
the claim with signed values, observations on failure, malformed
operands, wrong stride, omitted constraints and modular wrap. Include
assurance limits for representations, gas and hidden effects.

## Revised eligibility experiment

After the first pilot the compiler owner proposed an upfront guard for
strictly widening unsigned reductions. In addition to the raw count cap,
require a checked cast of the sum of the first accumulator and the count
times the maximum input value, computed in the field. Fallback must
retain all checked additions and the original overflow point. Establish
that no fast-path prefix can overflow. Test the first failing length and
first failing seed. Record false negatives for safe low-valued inputs
whose worst case does not fit.

## Mathematical results

With a one-cell pop, define `n = (end − start) mod P` and use a canonical
representative in the Cairo field. The two checks permit the fast path
exactly when

```
n < 2^64
first_sum + n × (2^input_bits − 1) < 2^accumulator_bits
```

The first condition implies the estimate is strictly below 2¹⁹², so its
field computation is exact. The second implies every prefix sum fits.
For example, the maximum u32 input is 2³²−1. With zero initial sum the
largest count accepted by the u64 estimate is 2³²+1. A first sum of
one makes that same estimate fail. The fallback is essential, since
a worst-case estimate can reject an input whose actual total fits.

* [Casts.lean](Casts.lean) models the existing Sierra-to-CASM
  `range_reduction`, `validate_under_limit::<2>` and
  `build_u128_from_felt252` field and RC constraints. It proves the
  exact allowed branch flags and existence of matching witnesses.
  For widths up through 64, a failed conversion uses a linear split
  with three RC accesses and an exclusion of the maximal first limb.
  For u128, the high limb is necessarily nonzero on failure and its
  maximal value requires a zero low limb.
* [Sum.lean](Sum.lean) shows that a complete sequence of successful
  unit-stride pops up to the first equality has exactly the modular
  distance as its length. The proof does not assume a global u32 length
  bound. It proves the earlier delayed-error proposal preserves the
  mathematical result or a single fixed panic, under the stated
  assumptions. It does not preserve observation order on an overflowing
  prefix.
* [Headroom.lean](Headroom.lean) proves the stronger upfront eligibility
  test, including witness existence, exact field estimate, every prefix
  fitting on success, and checked execution under either failed gate.
  The original first checked add remains effective. The arithmetic
  proof allows any unsigned element limit below the accumulator limit
  supported by the stated cast semantics.
* [Counterexamples.lean](Counterexamples.lean) checks bad witnesses
  admitted by removing required constraints, signed cancellation, an
  incorrect stride, malformed input, a bound off by one and a symbolic
  count that would wrap without a cap. These examples delimit the
  claim. In particular an early panic is observable if reads, gas or
  external effects are visible as the computation progresses.

The mathematical model assumes width-valid input values, readable span
storage, one-cell advancement, fixed memory and no gas- or
resource-sensitive observation. It concerns the arithmetic, guard and
pop relations. Matching compiler output is a separate obligation.
Ordinary Sierra declares the result of `array_len` as u32. The raw
difference argument applies specifically to the emitted one-cell
implementation with the independent u64 check still present.

Run `python3 rounds/sumproof/math_review.py` from the challenge root.
Lean 4.36.0 and Python 3.14.6 passed across all ten strict widening
pairs from u8 through u128. The deterministic Python controls exercised
660 headroom boundaries, 960 modular pointer spans, 480 conversion
cases and 3,840 short sequences, of which 2,011 entered the fast path
and 1,829 fell back. They complement the universal Lean arguments.
