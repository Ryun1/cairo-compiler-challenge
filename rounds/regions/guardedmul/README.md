# Guarded full-precision quotient and remainder

## Plan before implementation

Use mixedmul dd20f46a1 as the direct control. Also compare against
pricescales 327cadb77 to distinguish the cost of the extra path
from the earlier unconditional multiplication improvement.

Investigate adjacent full-width products and quotient/remainder
calls with a statically nonzero denominator. If both factors have
zero upper words, their product and the complete quotient fit
in u256. Use an ordinary u128 wide product and a u256 division
in that case. Otherwise retain the mixed-radix product and the
original u512 division. Preserve the remainder and both high
quotient limbs. Retain the denominator validation and every
caller failure or observable effect in the original order.
Reject shared intermediate products, intervening operations,
wrong identities, missing capabilities and invalid graph shapes.

Target the unchanged OpenZeppelin 2.0.0 u256_mul_div library,
both rounding directions, checked cast failures, near-boundary
divisors, aliasing, the full unreduced quotient and real mixed
batches. Check independent expected values and exact low-path
mathematics. Do not replace or remove an outstanding verification
token. Do not change Sierra, corelib, the VM, gas costs or judge.
Measure paired release A B B A runner counters and class sizes,
including high-limb adverse costs, holes, ABI and selectors.
Report static worst-case gas separately from executed steps.
Do not adopt a default transformation that silently increases
material high-limb or general-purpose costs.

### A reusable field arithmetic lemma

The two-word division verifier requires that its field carry
satisfying c² = c is a bit. Run
`lean -j1 -M1600 -DwarningAsError=true Prime.lean` to replay the
standalone kernel proof. For the Cairo modulus P, the explicit
root raised to 2^191 is −1 modulo P. Repeated modular squaring
checks the certificate with integer arithmetic. Every nontrivial
divisor d of P inherits the certificate. Therefore the first 2^192
powers are distinct modulo d, so d ≥ 2^192. Two such factors
cannot multiply to P. The gcd argument then excludes every other
idempotent. The proof uses Lean Std and no additional axioms.
