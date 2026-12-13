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
