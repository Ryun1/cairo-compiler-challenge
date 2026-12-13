# Signed updates that change direction

Before measurement. The proposed change to af2058f56 can replace every
checked prefix with one final guard when each prefix lies between the
opening position and the final result. A second form recognizes repeated
SSA operands. It may replace many additions by multiplication by a literal.
The crucial observable is the *first* failure, including the checked
operator and the direction. Reaching a safe final mathematical value does
not imply that every prefix was safe.

Compile independently generated typed callers with both compilers in
A B B A order, retaining the words, hints and typed Sierra. Exercise
positive and negative endpoint bridges, repeated increments of either
sign, near-miss bridges, and observed prefixes. Use i16/i32/i64/i128,
both addition and subtraction. Check the exact operation performed by
the emitted code, panic payloads, hint constraints and range-check
pointer updates. Compare concrete instruction counts on successes and
failures separately. For the transformed cases connect a symbolic word
replay, including multiplicity and prefix bias, to the corresponding
mathematics. Challenge incorrect hint choices and arithmetic mutations.

This gate targets emitted arithmetic in the selected functions with
sufficient gas. It cannot establish general compiler correctness, timing
or gas equivalence, proof-system improvements, or safe eligibility for
a different source program.

## Observations

A is af2058f56c179ff71c60c061ea736c0134499f9f. B is
b1225347895b106c6d332ff5c2106d363cddc665. The release command line
and gas-checked assembler agree on every image. Both builds were
captured in A B B A order on Apple M4 Max, macOS 15.3.1, Rust 1.97.1
with Python 3.14.6 and Lean 4.36.0.

The 84 changed programs decreased from 21,260 to 6,948 total words,
including panic helpers. All 48 near misses were byte-identical.
The following rows are addition cases. Each instruction count starts
at the typed entry and includes the return. Columns separated by an
arrow show A → B.

| Entry | Module words | Success steps | Success RC | First failure steps | Last failure steps |
|---|---:|---:|---:|---:|---:|
| i16 repeated ×32 | 1,399 → 68 | 198 → 13 | 64 → 2 | 21 → 21 | 206 → 21 |
| i128 repeated ×32 | 1,303 → 65 | 134 → 11 | 32 → 1 | 21 → 21 | 144 → 21 |
| i128 repeated ×2 | 103 → 65 | 14 → 11 | 2 → 1 | 21 → 21 | 24 → 21 |
| i128 single signed correction | 147 → 65 | 20 → 11 | 3 → 1 | 22 → 21 | 30 → 21 |
| i128 two signed corrections | 271 → 66 | 34 → 12 | 6 → 1 | 22 → 22 | 44 → 22 |
| i128 live prefix | 142 → 104 | 18 → 15 | 3 → 2 | 21 → 21 | 28 → 25 |
| i128 fixed literals | 164 → 122 | 24 → 19 | 3 → 2 | 22 → 22 | 35 → 30 |

With live or observed prefixes, the first check remains. Only the
suffix becomes multiplication by two followed by the second check.
The fixed case combines 3 and 17 but retains the specialized +1 or
−1 boundary test and the last ordinary check. Negative initial moves
are also covered.

The concrete gate compared 39,660 input pairs including 14,860 faults.
There was no step or RC regression in this set. Every transformed
caller was exercised at each possible source failure position.
The unchanged controls included 344 tests whose final mathematical
value was in range after a genuine earlier overflow or underflow.
For example, with a signed byte x equal to −128 and i16 opening
balance MIN, adding 127, x and then 128 underflows at the second term
and would look valid if only the total were checked.

The interpreter matched every constrained RC value and cursor advance.
It checked 1,560 additional executions with P−1 as the nonzero witness,
rejected 14,888 incorrect branch traces on the RC constraints and
caught an altered literal or multiplier in each of the 84 changed
programs. The adversarial tests alter data used by execution. They do
not rely on a checksum failure.

## Verification

Run from the challenge root.

```sh
python3 rounds/envelopecheck/check_envelope.py
python3 rounds/envelopecheck/traces.py
python3 rounds/envelopecheck/traces.py --long
```

The first command also runs the general Lean argument in Exact.lean.
`Updates.same_results` equates the possible accepted source and fused
outcomes for each admissible signed region and unrestricted valid
pivot. It permits arbitrary comparison witnesses along reached paths,
and constructs witnesses for every source outcome. The gate generates
132 per-source coefficient identities and 84 region theorems with
concrete widths, exact subtotal bounds and mathematical prefix checks.
The direct trim and observed-zero guards use field injectivity.

The second and third commands replay exact words against symbolic
inputs with the restricted interpreter in relationcheck. A constant
multiple is accepted only in the supported instruction form. Its
semantic equation is kernel-checked separately. Each path checks the
stack frame, hint PCs and operands, RC cells, status and panic payload.
A complete return starts at PC zero even when a long case is split
over multiple theorem files. The trace count includes syntactic paths
that the signed bounds disallow at runtime.

Append `--rebuild` to the first command to compare against fresh A B B A
compilation with release artifacts in `workspace/certified` and
`workspace/envelope`. The mapping from generated Cairo to the reference
formulas, parsing, instruction decoder and correspondence between the
restricted model and the VM remain trusted. The mathematical proofs
and symbolic path checks are separate obligations.

Both interleaved builds reproduced every recorded artifact. All 216
generated algebra and outcome theorems passed. The main trace gate
covered 1,388 full paths. The extended gate added 260 original paths
with all 32 checked terms retained in their respective images. Together
these check 1,648 symbolic traces of the 216 distinct before/after
images counted with one copy of each unchanged control.
