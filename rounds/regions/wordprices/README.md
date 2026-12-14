# Checked u256 products and charges

## Plan before measurement

The control is a34e53e08846f0c69c2657983905ac0af464baf0
(frontier). The candidate uses existing Sierra and VM operations,
the same corelib and the same tariffs. No judge or core changes.
The current compiler can remove multiplication by a zero limb,
some products which fit in 128 bits, and adjacent sums of words.
A common calculation outside those cases is a sum of quantities
times unit prices, where u128 times u64 gives a valid u256 result
with a potentially nonzero high limb.

Test a bounded expression plan over canonical checked u256
addition and multiplication. Use the exact widened SSA operand,
a bound for every operation and a strict field injection guard
before choosing field arithmetic. Prove every original checked
intermediate fits, including branches whose final output might
be small. Computing all private products and subtotals this way
should require a single split per live word output. Compare
multiple outputs, repeated inputs, scalar-width products,
cross-limb results and real dispatch with storage. Preserve
all unrelated effects, control flow, aliases, wrapper and
ABI semantics. Keep every potentially failing calculation
checked and in order. Verify that custom implementations and
unsupported targets cannot take this path. If a cost policy
regresses, preserve the evidence and retest any revision.

Use release A/A and interleaved A B B A with exact output and
resource checks. Include broad application and corelib controls,
compiled contract and selector comparison, a Lean proof of
the arithmetic model, and independent checks of emitted code.
Separate local execution, bytecode and gas counters from fees
and proof generation. No end-to-end prover measurement.

## Candidate and economics

The isolated compiler commit `e6208b78a11eabc592d0320eb69ad3e94f341fb7`
has tree `a2f4beaed23ae0028ce2c160233bf01f1094a00c`. A fresh local
`git am` against the stated parent reproduced that tree.

The pass inspects the resolved unsigned operators and widening conversions,
then propagates exact nonnegative upper bounds over SSA definitions.
A private edge has a single owner, which may consume its value twice.
A visible result requires the ordinary two-limb representation. A tree
must contain an eligible multiplication whose upper bound exceeds 128
bits. A purely small product retains the earlier compiler path. Nothing
is moved across unrelated work. Invalid successor projections, unexpected
uses, a bound reaching 2^251 or missing backend capabilities prevent
the affected rewrite. A final validation failure abandons the proposed
copy. Exact corelib IDs, current unsigned semantics, word layout and
target facilities remain trusted inputs.

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1 release,
one runner thread. No wall-clock or prover timing conclusion. The
local test counters below matched in A/A and both A B B A captures.
The new billing contract uses library dispatch, storage, an item span
and an account balance. Each path calls the contract three times,
reads six slots, writes four slots and checks both the returned
and stored balances. The numbers include building the input and
checking results. Production transaction fees are outside the measurement.

| Case | Steps A → B | Gas estimate A → B | Range checks A → B | Holes A → B |
|---|---:|---:|---:|---:|
| Empty | 481 → 481 | 382,910 → 382,910 | 22 → 22 | 73 → 73 |
| One item | 756 → 643 | 413,680 → 400,280 | 68 → 38 | 78 → 78 |
| 64 items | 18,081 → 10,849 | 2,352,190 → 1,494,590 | 2,966 → 1,046 | 393 → 393 |
| 256 items | 70,881 → 41,953 | 8,260,030 → 4,829,630 | 11,798 → 4,118 | 1,353 → 1,353 |
| 64 high-limb items | 18,209 → 11,233 | 2,363,710 → 1,545,150 | 2,966 → 1,174 | 265 → 73 |
| Exact balance exhaustion | 758 → 649 | 413,860 → 401,070 | 68 → 40 | 76 → 73 |

Billing CASM fell from 1,552 to 1,397 words and Sierra from 749 to
684. The compiled class hash changed. ABI, three external selectors
and compatibility stayed the same. This compares the whole new test
contract independently of the seven existing compiled class controls.

The separate 78-test arithmetic suite compares independent Python
integer calculations with compiled Cairo assertions and checks both
successes and failures. Of those tests, 67 decreased steps, checks and
gas and 11 remained identical. Holes decreased in 59, increased in
seven and stayed level in 12. Increases range from one to eight holes,
including shared exports and underfunded charges. Every additional
hole case also saved more steps than it added holes. That comparison
is descriptive and carries no assumption about a prover's weightings.
Opaque full-width products, custom conversion, masked overflow and
small products stayed unchanged.

| Arithmetic case | Steps A → B | Gas estimate A → B | Range checks A → B | Holes A → B |
|---|---:|---:|---:|---:|
| One maximum-width price | 59 → 35 | 7,230 → 3,710 | 9 → 3 | 9 → 1 |
| Four evaluations of a 16-item sum | 3,006 → 322 | 366,020 → 36,140 | 696 → 4 | 157 → 21 |
| One 16-item sum at input maxima | 791 → 95 | 92,180 → 9,710 | 174 → 3 | 10 → 1 |
| Four subtotal squares | 514 → 86 | 66,020 → 12,540 | 120 → 4 | 57 → 21 |
| 248-bit product bound | 281 → 41 | 34,160 → 4,310 | 69 → 3 | 13 → 1 |
| Shared export | 135 → 89 | 16,800 → 12,160 | 20 → 6 | 19 → 24 |

## Assurance

`Product.lean` proves bounds and equality for **every prefix** of each
accepted natural add/multiply schedule, including a general observer
on the computed values. It composes the earlier split relation with
the result and proves uniqueness and existence of its limbs. The
proof neither assumes a truthful high-limb hint nor infers safety
of the earlier products from a small final result.

`capture.py` records 15 complete standalone assemblies. The CLI
and the graph-linked assembler agreed on the full CASM. The 16-item
sum shrank from 969 to 71 signed words. `translation.py` independently
decodes operand registers and references and checks them against an
independently constructed source schedule. Lean 4.36.0 checked the
source and decoded bounds, the arithmetic identity for all in-range
inputs, output split relation, complete expected encoding including
both return arms, and hint text and locations for 11 programs.
54 mutations failed their individual proof checks. The literal,
opaque, small and over-field cases remain captured and executed,
outside that 11-program template. The source-to-model mapping,
reviewed instruction and split semantics, Rust matcher, CFG rewiring
and VM are outside the kernel proof.

## Reproduction

Use the named clean worktrees in `workspace`. Build
`cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
The compiler branch passed `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(123 tests). Set `RAYON_NUM_THREADS=1`. From this directory,
`python3 review.py` rechecks the retained evidence including Lean.
`python3 capture.py` also recompiles and checks exact artifacts on
the pinned machine. To generate new receipts use fresh paths, never
replace existing sidecars, and build a separate `frontier-classes`
with the same link utility if missing.

```sh
python3 ../commission/link_tools.py control_links.json frontier words
python3 ../commission/link_tools.py links.json wordprices words classes
python3 fixtures.py control.json --baseline frontier --candidate frontier
for file in one two
do
    python3 fixtures.py "$file.json" --baseline frontier --candidate wordprices
done
python3 contract.py billing.json
python3 capture.py --run assembled.json
python3 translation.py proof.json
for file in language repeat
do
    python3 ../../language/examples.py "$file.json" --baseline frontier --candidate wordprices --application
done
python3 ../../global/compile.py classes.json --baseline frontier --candidate wordprices
python3 ../../flow/core.py core.json --baseline frontier --candidate wordprices
python3 review.py
```

The two A B B A application captures matched all 146 cases with
identical counters. Corelib retained all 738 counters and the
three existing ignored print tests. The seven contract controls
retained size, ABI, selectors, compatibility and compiled hashes.
