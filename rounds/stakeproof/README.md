# Symbolic verification of the weighting function

Before implementation. Use the recorded class from [divisioncheck](../divisioncheck)
with compiler 900df2e9a036807b1b7c88a20866b99939d477c0. The previous
gate proved the dynamic division windows and numerical policy separately.
It tested the complete 221-word computation on concrete inputs.

Hypothesis. A small symbolic evaluator can connect the enclosing
instructions and all panic helpers to the policy on all typed inputs.
Check every branch including apparently infeasible ones. Cover actual
relative jumps, all stack displacements, input and output RC pointers,
hint and scratch references, final checked addition, exact panic tags
and terminal frames. Use the existing verified dynamic division
summaries, retaining the distinction between typed summaries and
ordinary machine instructions. Mutation tests should reject changed
effects, incorrect join bindings and weakened checks.

Do not change class sources, compiler, VM, release dependencies,
prior proofs or existing judges. Restrict the claim to this compiled
function under valid external frames and fresh memory. The full
Starknet entry, system calls, gas, AIR and proving remain separate.

## What is now bound

The input is the canonical result of [the previous capture](../divisioncheck).
Its SHA-256 is checked before extraction. The standalone Sierra helpers
are not used as substitutes for the five actual class segments below.

| Function ordinal | Class word | Words | Role |
| ---: | ---: | ---: | --- |
| 392 | 69,572 | 221 | Compute both contributions and add them |
| 219 | 47,242 | 5 | Emit `Division by 0` |
| 285 | 54,986 | 5 | Emit `Option::unwrap failed.` |
| 185 | 42,080 | 5 | Emit `u128_add Overflow` |
| 167 | 38,594 | 7 | Allocate and return a one-word panic span |

`bind.py` parses structured class hints, extracts the five segments
and six division site records, and generates a single Lean input.
The checker evaluates the actual words with kernel reduction. It
also computes the union of reached word offsets and hint PCs over
**all symbolic branches**. That union must cover all 243 words and
all 14 hint locations. Reachability in this check includes infeasible
branches, unlike concrete test coverage.

The function takes four u128 values. Write a and b for the amounts
and d and e for the totals. The independent integer policy is as follows.

1. A zero d returns the division-by-zero packet immediately.
2. Take the integer quotient of a × 7,500,000,000 by d. Failure to fit
   in u128 returns the option-unwrap packet.
3. A zero e contributes zero. Otherwise take the integer quotient of
   b × 2,500,000,000 by e and perform the same narrowing check.
4. Return the u128 sum if it fits. Otherwise return the addition
   overflow packet.

`Weight.Certified` requires the symbolic tree to agree with this policy
for every typed input. The same result must be possible for ordinary
hints and must be the only possible result with arbitrary arithmetic
witnesses. A successful frame uses a zero tag, padding zero and the
exact computed scalar. Failure uses tag one and returns the matching
one-word span. The final AP must have advanced 52 slots and the RC
pointer must agree with the number of consumed checks on each return.

The upper bound of **18 range checks** is attained. Input
`(0, 2^128−1, 1, 1)` takes the narrow-denominator path twice,
with eight checks for the first successful weight and ten checks for
a failed second narrowing. This is a valid helper input. No claim is
made that a particular on-chain staking history can supply it.

## How the proof is structured

* `Spec.lean` defines field expressions, an independent control tree,
  arbitrary and ordinary hint modes, and their common return policy.
  A comparison flag is private to a conditional and only zero versus
  nonzero is observed. A failed narrowing admits arbitrary high and
  low witnesses in the unrestricted mode.
* `Walk.lean` symbolically evaluates a closed instruction subset. It
  checks actual displacements, AP updates, tagged locations, calls
  and returns. Scalar reconstruction produces an equality. Inverting
  the final field equality to obtain a missing overflow remainder is
  allowed only for the known additive constant 2^128. Unknown opcodes
  and unsupported pointer arithmetic fail the check. Resource cells
  must be consecutive. The evaluator permits one private panic
  allocation and tags the segment separately from stack, code and RC.
* Six divisions use the verified subroutine in [divisioncheck](../divisioncheck).
  Each site must have exactly the actual word slice and emitted hint.
  Every scratch slot except the two outputs becomes opaque to the
  continuation. `Sound.lean` derives the result and a satisfying
  scratch extension directly from numerical preconditions.
* An invalid division summary would permit **every** outcome in
  arbitrary-hint mode, and none in ordinary mode. `Math.lean` proves
  the unique policy outcome in both modes. `Sound.lean` then excludes
  an uncovered division along any path that satisfies the preceding
  constraints. The enclosing proof therefore does not assume the
  compiler inferred the right interval at each use.
* `Meter.lean` counts checks along feasible paths, proves that this
  accounting leaves the set of outcomes unchanged, bounds each path
  by the tree maximum, and constructs a witness reaching that bound.
* `Scope.lean` combines the word and hint coverage, the checked site
  summaries, the outcome theorem and the resource statements. The
  generated `entire` theorem uses `decide +kernel` on the captured
  image. No native evaluation axiom is accepted.

## Limits

The instruction subset and symbolic reduction rules are the trusted
machine model. There is no separate mechanized refinement from this
model to an external VM or AIR. The proof assumes the typed helper
frame, valid pointers and return addresses, immutable disjoint segments,
fresh stack and builtin storage, correct 128-bit range-check semantics,
a valid fresh segment allocation and sufficient execution resources.
The Python conversion of the archived artifact and the selected ABI
remain review inputs. The theorem starts at the weighting function,
after its caller prepared the arguments. It covers no storage reads,
checkpoint updates, entry wrapper or call frequencies. It establishes
no gas price, timing gain or end-to-end proving result.

## Negative controls and replay

On the first mutation pass, changing bit 63 of the two unreachable
contradiction immediates at 69,636 and 69,728 left a contradiction.
Both still compared the saved caller PC with an unequal pointer.
The evaluator now checks specifically for the canonical saved PC and
its one-word successor, declining unmodeled pointer arithmetic.
The completed executable check rejects flips of bits 0 and 63 at
each of the 243 word positions and all 14 individual hint removals.
Twelve targeted negative instances were additionally discharged in
the kernel. These include a panic packet, an infeasible path, a
weight, a limit check, branch offsets and a sum operand. They are
translation checks against this fixed artifact. A different valid
encoding of the same policy could require a revised certificate.

Run from the challenge root with Python 3.14 and Lean 4.36. No Rust
linking, source project or network is needed. The optional second
command writes the generated declaration to a fresh file for review.

```sh
python3 rounds/stakeproof/bind.py
python3 rounds/stakeproof/bind.py --emit /tmp/WeightFunction.lean
```

The generated input SHA-256 is
`7f7ba63019ce9a7d97c310ddd8292f56586d684d62760f4ee546d5c5a322dd07`.
The proof runner requires the theorem names and checks the reported
axioms against propositional extensionality, classical choice and
quotient soundness. The 500 executable mutation checks are an
additional regression screen and are excluded from that theorem.
