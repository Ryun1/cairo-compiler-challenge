import Std

namespace Divisor

-- Sierra uses inclusive interval endpoints for the two bounded outputs.
theorem outputs (x limit d : Nat) (hx : x ≤ limit) (hd : 1 < d) (fits : d ≤ limit) :
    x / d ≤ limit / d ∧ x % d ≤ d - 1 ∧
    limit / d ≤ limit ∧ d - 1 ≤ limit ∧
    x % d + d * (x / d) = x := by
  have remainder := Nat.mod_lt x (show 0 < d by omega)
  exact ⟨Nat.div_le_div_right hx, by omega, Nat.div_le_self _ _, by omega,
    Nat.mod_add_div _ _⟩

-- The specialization uses KnownSmallRhs. Its multiplicative check does
-- not wrap in the Cairo prime field, even at the top eligible divisor.
theorem small (d : Nat) (hd : d < 2^122) :
    (d + 1) * 2^128 < 2^251 + 17 * 2^192 + 1 := by
  have h := Nat.mul_le_mul_right (2^128) (show d+1 ≤ 2^122 by omega)
  omega

theorem cast (x upper cap : Nat) (hx : x ≤ upper) (ok : upper ≤ cap) :
    (if x ≤ cap then some x else none) = some x := by
  simp [Nat.le_trans hx ok]

#print axioms outputs
#print axioms small
#print axioms cast
end Divisor
