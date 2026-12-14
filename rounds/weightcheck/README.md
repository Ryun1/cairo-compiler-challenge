# Check the accumulator passed into the recursive call

The original plan was overwritten during concurrent work on dynamic
division, now in divisioncheck. This description is reconstructed after
measurement. Take the typed runtime tests in batchcheck and connect
the two actual compiled sequences to the same source equation. Use
the net functions with one through sixteen updates. Reject non-data
operands, unknown words and incorrect control flow. Check the previous
total independently of both record fields. Include a mutation per word.

Run `python3 rounds/weightcheck/check.py` from the challenge root with
Lean 4.36. The decoder requires complete consumption of the pinned hint
dump, an exact gas comparison, matching relative destinations for the
recursive call and panic routine, and an explicit assignment for each
new AP cell. Kernel reduction re-encodes each trace against the real
words and checks that symbolic execution supplies six arguments in
the required order. A second theorem compares the arithmetic result
for every value of the previous accumulator and both input terms
modulo the Cairo prime. Both releases passed all seven lengths
(1, 2, 3, 4, 8, 15 and 16). Of the 650 single low-bit changes,
635 fail decoding. The other 15 re-encode as alternate instructions,
each with a Lean-checked counterexample to the integer equation.

This is a model of the successful, nonempty recurrence. It assumes
the named entries, frame layout, typed inputs, successful gas check,
index increment and instruction semantics. Exit handling, general
memory safety, gas adequacy and the VM itself are outside the proof.
The boundedness needed at projection is separate in charges and
weights. The independent VM cases cover the public return boundary.
