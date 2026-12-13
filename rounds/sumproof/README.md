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

## Planned emitted-code check

Compare the budget-256 stack-loop compiler at `cf0b47df8` with the
new compiler at the same budget, using all ten strictly widening
unsigned width pairs. Expect an explicit raw u64 check, a second
worst-case check, an unchecked addition only in the admitted loop,
a final cast and an ordinary fully checked fallback. Check both
transfer routes, the input, sum and cursor references, the failure
paths, exact CASM encodings for the guards, and preservation of the
other functions. Include malformed-artifact controls. Keep machine
proofs of the mathematical obligations distinct from the executable
validation of the extracted code.

## Emitted results

[The retained paired capture](receipt.json) compares
`cf0b47df83f8ba246eb7a599fabd26fdb3973bf5` with
`72a8101ef3e48c10fa4f0ab198434114f6610b33` at budget 256 on both
arms. Two matching A B B A captures used one Rayon thread on an Apple M4 Max with macOS
15.3.1, Rust 1.97.1, Lean 4.36.0 and Python 3.14.6.

| Destinations | Pairs | Whole CASM words per source A → B | Words matched by Lean per B | First withdrawal A → B |
| --- | ---: | ---: | ---: | ---: |
| u16, u32, u64 | 6 | 181 → 329 | 106 | 1640 → 3890 |
| u128 | 4 | 175 → 325 | 108 | 1540 → 3890 |

All ten pairs entered the guarded implementation. The ten complete images
grow from 1,786 to 3,274 words. The first withdrawal in the generated
function rises materially. At an entry budget of 2,000 the old withdrawal
would succeed and the new one would fail. These results support explicit
opt-in and a separate assessment of short-path costs. They measure code
and gas-check constants, not prover throughput.

* [collector.py](collector.py) links the [original frontend
  driver](../tailproof/frontend.rs) and [assembler](../tailproof/assemble.rs)
  via Cargo fingerprints. It checks agreement with the standalone
  gas-checked backend.
* [sierra_check.py](sierra_check.py) reconstructs every row of the
  specialized candidate loop from its original peeled form and replays
  typed ownership across all branches. The other functions have identical
  resolved Sierra rows. It checks exact comparison and split hints,
  the initial checked addition, its error target, and zero versus
  nonzero gate routes. The 53-row checked fallback has identical
  instruction words to the original steady loop in every pair.
* [Bridge.lean](Bridge.lean) checks 1,068 contiguous words across the ten
  candidates. It checks the raw span difference, both cast templates
  including their malformed-witness traps, the maximal-element constant,
  multiplication and addition, gas charge and reload, each cursor
  update, field addition, back jump and final cast. Each exact image
  comes with the arithmetic proof that the admitted path has no
  failing prefix and its final downcast cannot fail.
* [replay.py](replay.py) independently executes the actual instructions
  from the first successful checked sum through either fallback's
  entry or the final conversion. It checks AP-relative operands, all
  RC addresses and values, the gas argument, cursor and accumulator.
  Replay passed 660 fast-path cases, 540 failed headroom gates and
  90 failed length gates. This includes non-Boolean flags and simulated
  large modular distances rejected before any memory read. It rejected
  1,470 changed branch decisions or split limbs. These counts are
  deterministic trials on ten images and include repeated input
  combinations under different flags.
* [review.py](review.py) rejects 390 edited words in Lean and 110 changed
  graphs, bindings, hints or earlier instructions in Python. This is an
  intentionally narrow template check. It also rejects benign unreviewed
  changes such as reversing the factors of a multiplication.

The mapping of instruction templates to field constraints is hand
reviewed, with separate executable checks. The extractor, numeric
Sierra parser, register bindings and Python replay are outside the
Lean kernel. There is no proof here of the full CPU, of the behavior
of an arbitrary compiler input, or of metering equivalence. The original
and fallback additions still rely on the ordinary checked unsigned add
implementation. The raw length defense depends on the actual cast
remaining present, which is checked in this artifact.

Run from the challenge root. Rebuilding also requires the exact release
worktrees `workspace/tail` and `workspace/reductions`, compiled artifacts
and machine metadata. A separate host can capture to a fresh path and
compare program contents.

```sh
python3 rounds/sumproof/review.py
python3 rounds/sumproof/review.py --rebuild
python3 rounds/sumproof/collector.py workspace/sumproofrun/independent.json
```
