# Runtime u128 division and hint safety

Prior to measurement, expect the existing u128_safe_divmod implementation
on compiler fbf9cda82 to accept two overlapping sets of division witnesses.
The comparison hint is used for branching. For any nonzero branch flag,
the quotient must be small. For zero it is the divisor that must be small.
Neither branch may depend on the honesty or Booleanity of the flag. Both
can hold for the same input. The two cases should suffice for all valid
runtime u128 operands and rule out field wrap in the final reconstruction.

Check actual words and hints, both jump destinations, the order and
offsets of four range-check accesses, scratch allocation and outputs. Give
a witness for every legal input and characterize all admissible flag
values. Check the zero boundary, the exact square-root boundary, maximum
operands, non-Boolean flags, malformed quotient and remainder, and removal
of individual constraints. Inspect any elision-candidate runtime calls
using the same validator, preserving the caller's division-by-zero branch.
This is a verification experiment. No performance claim or judge change.

## Results

The [capture](receipt.json) contains every standalone source, Sierra text,
CASM text, word, hint, and debug binding for the measured divisions. Two identical captures were obtained. The
two compilers were run in A B B A order with one Rayon thread on an Apple
M4 Max with macOS 15.3.1, Rust 1.97.1 and Lean 4.36.0.

* A is `fbf9cda8207660f167c57b81429b8d4ded5a5fe5`.
* B is `9e38028fa587e0ca27f17c281028d4b4e1998f3a`.

| Source | u128 sites A → B | Certified images | RC cells per success in B | AP change in B |
| --- | ---: | --- | ---: | ---: |
| `divide` with NonZero divisor | 1 → 1 | A and B | 4 | 10 |
| `chain` using the first quotient | 2 → 2 | A and B | 8 | 18 |
| `guard` returning `x / d, x % d` | 2 → 2 | A and B | 8 | 18 |
| `rate` after u128 → u256 conversions | 0 → 1 | B | 4 | 12 |
| `both` after u128 → u256 conversions | 0 → 2 | B | 8 | 20 |

On a zero divisor the three guarded functions consume no RC cells,
preserve the specified AP change and return a panic array containing
`Division by 0`. The unguarded functions have a NonZero precondition.
The two original u256 callers in A were retained as negative controls
on the site inventory. Their wide implementation is outside this proof.

Across both arms there are 13 checked sites with four distinct instruction
sequences, inside eight certified program images with five distinct
encodings. Lean rejects 1,754 edits to the sites and 175 edits to the
callers. Each site was also tested with 256 operand pairs, reusing the
same corpus across sites. With flags 0, 1, 2 and p−1, the operational
model accepts 2,080 zero and 5,811 nonzero flag trials and rejects
5,421 inadmissible flag trials. All 47,346 single-cell witness corruptions
are rejected. The 52 omitted-check controls consist of four distinct
malformed witnesses tested against all 13 sites.

## What is checked

[Runtime.lean](Runtime.lean) proves the complete scratch relation over
the Cairo field using canonical natural representatives. Let x be the
dividend, d the positive divisor, q and r the Euclidean results and H
equal 2⁶⁴. The exact admissible flags are zero when d < H and any nonzero
field element when q < H. Both alternatives can be legal. The suggested
hint always selects a legal arm. The field equations force the same
quotient and remainder on every legal arm. All four range checks are
individually necessary under these hypotheses. The proof gives explicit
counterexamples when any one of them is omitted. A later pass could
still remove a check after proving a stronger input invariant.

[Site.lean](Site.lean) checks the emitted 17-word fragment for both
branches, the relative control transfers, the input and result references,
both hint records and all AP changes. The exact RC offsets from the input
pointer are 0 through 3. Their contents are q, r, d−r−1 and the chosen
small operand shifted by 2¹²⁸−H. The output pointer advances by four.
The proof constructs a fresh seven-cell trace for each admissible flag
and proves that any satisfying trace is the canonical one for that flag.

[Caller.lean](Caller.lean) executes the containing bytecode symbolically,
including the zero check, nested call frame transitions to the panic
helpers, allocation, return cells and both limbs of widened outputs.
Each site is a macro step checked against the corresponding slice of the
full image. It consumes the proved constraint relation and exposes only
the two result cells. Lean proves that each admitted input has a
satisfying execution and every satisfying execution returns the required
values, including the panic payload where applicable. It checks exact
AP and RC movement separately. The three overlapping pairs have an
additional equivalence theorem projecting out RC consumption. Those
pairs are identical code here. This theorem also admits single-site
and two-site implementations of the same guarded source.

[collect.py](collect.py) and [assemble.rs](assemble.rs) use each
compiler's own gas-checked release libraries. The extractor checks
Sierra argument and result types, statement bounds, references and
tracking state. It must agree with the CLI CASM text. Python checks
the site inventory, independently reassembles the certified programs,
checks exact hints, and replays wrapper and site behavior in
[wrapper.py](wrapper.py) and [model.py](model.py). [review.py](review.py)
generates the exact positive and negative Lean goals with
`decide +kernel`. The mutation suite covers word bits, jumps, result
offsets, truncated code, pointer increments, hint destinations and
missing sites or allocations.

The boundary assumes correctly typed arguments, fresh disjoint scratch,
builtin and array storage, and the stated RC and segment behavior.
The Lean semantics are specialized to these encodings and abstract
over memory relocation, unused cells and the implementation of builtin
checks. The source specification, ABI, extractor and Python checks
remain review inputs. This is not verification of arbitrary Cairo,
the compiler pass itself, the general VM or AIR, gas, or prover time.

## Reproduce

Run from the challenge checkout. The retained replay uses Python and
Lean only. The byte-exact rebuild also needs the release worktrees in
`workspace/outputs` and `workspace/elisionrun/runtime` with the same
binaries, Cargo fingerprints, linked libraries and machine metadata.
For a separate machine, capture into a fresh path and compare programs
independently of compiler binary and host fingerprints.

```sh
python3 rounds/runtime128/review.py
python3 rounds/runtime128/review.py --rebuild
python3 rounds/runtime128/collect.py workspace/runtime128run/independent.json
```

## Follow-up hypothesis

For the combined guarded pricing branch `3f17988a1`, compare directly
to `9e38028fa`. Expect both guarded quotient and remainder tuples to
reduce to one site apiece and four fewer RC cells on success. Require
typed equivalence of every caller, including the two widened paths and
zero-divisor panics. Keep the same corpus, checks and A B B A schedule.
These are deterministic artifact and constraint counts.

## Follow-up result

[The second capture](pricing.json) uses `9e38028fa` as A and
`3f17988a10cc3da19947fae9a7d23fed0c9811a4` as B on the same machine.
Two A B B A captures were identical and the overlapping compiler had
exactly the same programs as in the original experiment.

| Source | CASM words A → B | RC cells on success A → B | AP change A → B |
| --- | ---: | ---: | ---: |
| `guard` | 65 → 48 | 8 → 4 | 18 → 12 |
| `both` | 73 → 56 | 8 → 4 | 20 → 14 |

The other three caller bytecodes are unchanged. The same Lean relation
certifies 14 sites and ten complete callers, with seven distinct
images. The typed equivalence theorem now covers all five pairs. The
two changed pairs each have one remaining division, a 50% reduction
in RC cells on success and no change to the zero-divisor panic payload.
The gain comes from using both results of one fully checked computation.
The four necessary RC accesses of that computation are still present.
There were 1,798 rejected site mutations, 252 rejected caller mutations,
50,988 malformed scratch rejections and 5,838 wrong-branch rejections
in this second comparison. The comparisons overlap and counts should
be read separately.

The extra worktree for a byte-exact rebuild is `workspace/pricing`.

```sh
python3 rounds/runtime128/review.py --pricing
python3 rounds/runtime128/review.py --pricing --rebuild
python3 rounds/runtime128/review.py --pricing --capture workspace/runtime128run/pricing-independent.json
```
