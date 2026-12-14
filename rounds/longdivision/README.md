# Exact wide integer division by constants

Before measurement. Start from c8dca1b63. A full-width u256
dividend divided by a small nonzero integer d currently needs a
wide instruction and a separate multiplication witness verifier.
Try two smaller Euclidean divisions using only existing Sierra.
Let B = 2^128. Divide the high limb by d, then divide the high
remainder times B plus the low limb by d. Both quotients are
in [0,B). For 1 < d < 2^122 the second dividend is below dB and
even a hostile d·q+r with q,r below B cannot wrap modulo Cairo's
prime. Both bounded divisions qualify for KnownSmallRhs. For a
divisor d·B instead, divide only the high limb and keep the low
limb in the remainder. Include unit divisors at both scales.

Check signedness, type reconstruction, exact literal provenance,
consumer identity and order of the exclusive verification token,
backend capability, safe quotient and remainder range and order
of outputs. Never issue a wide hint without its verifier. Keep
the existing cheaper one-word path, non-literal paths, mixed-limb
divisors and unsupported targets unchanged. Validate field
uniqueness against arbitrary bounded witnesses in Lean. Inspect
generated programs and test dynamic callers, powers of two, decimal
fixed-point scales, neighboring cutoffs, non-powers, zero, rounding,
maximum values, runtime denominators and control effects. Test real
applicability and unchanged controls. Record adverse steps, gas,
memory, code size and range checks, including on individual paths.
Compare repeated interleaved measurements and A/A on one host.
