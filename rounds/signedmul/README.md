# Signed products and bounded linear combinations

Before measurement. Generalize the checked three-way interval machinery
to all four endpoint products. Optimize computations such as signed
weights, matrix entries, reconciliations and affine maps. For a signed
wide multiply followed by a checked narrowing, use typed operands to
establish the exact interval of the product and avoid the narrowing
test if every value fits. Every exposed wide result and any subsequent
overflow or effects must be preserved. Do not accept a proof for
absolute values only, or a bound on a later sum.

Check against 96339fde8 for mixed signs, maximum-by-maximum, minimum
times minus one, zero, literal coefficients, nested joins, full-width
arguments and escaping values. Use A/A and ABBA with fresh source
hashes, ordinary application, compiler and core checks, Lean and
separate inspection of emitted code. Account for code growth.

## Measurements

Apple M4 Max, macOS 15.3.1, one Rayon thread. Comparing 96339fde8
and 1acfaf9f2, both ABBA runs match and A/A is flat. Of 287 tests
217 have lower steps and estimated gas, 216 have fewer range checks,
168 have fewer holes. No increases. For 256 rows of signed weighted
adjustments, execution including input construction and the assertion
uses 9,506 vs 18,986 steps, 1,004,190 vs 2,203,210 gas and 767 vs
4,353 range checks. 318 signed, 185 branch, 146 application and
738 core controls were identical. The change handles narrow signed
products. The 128-bit implementation is separate.

Run `python3 rounds/signedmul/review.py` to check the receipts and
Lean proofs. Pass fresh output paths to fixtures.py here and in
signed and signedjoins, language/examples.py with --application, and
flow/core.py with `--baseline signedjoins --candidate signedmul`.
Use the baseline for both arms for the control. Formatting, scoped
Clippy and 125 compiler and lowering tests passed. See signedmulcheck
for independent bytecode replay, word counts and negative tests.

The Lean proof assumes the endpoint comparisons and typed operands
accepted by Rust, and a valid Sierra lowering. It proves that those
conditions cover the entire product, establish the least interval
when both endpoints are attained, and justify replacing the narrowing
check even when the wide value escapes. It does not verify Rust itself.
