import Std

namespace Tail.Checks

abbrev prime : Int := 2^251 + 17 * 2^192 + 1
abbrev bound : Int := 2^128

-- Native overflowing subtraction. A zero witness takes the underflow
-- arm with bias 2^128. A nonzero witness takes the unbiased arm. The
-- constraint, independently of the witness, determines the comparison.
def admissible (a b : Int) (flag : Nat) :=
  let bias := if flag = 0 then bound else 0
  (a - b + bias) % prime < bound

theorem compare (a b : Int) (flag : Nat) (ha : 0 ≤ a ∧ a < bound)
    (hb : 0 ≤ b ∧ b < bound) :
    admissible a b flag ↔ (flag = 0 ↔ a < b) := by
  have room : 3 * bound < prime := by decide
  unfold admissible
  by_cases zero : flag = 0
  · simp only [ite_eq_left zero]
    rw [Int.emod_eq_of_lt (by omega) (by omega)]
    omega
  · simp only [ite_eq_right zero, Int.add_zero]
    by_cases h : a < b
    · have neg : (a-b)%prime = a-b+prime := by
        rw [← Int.add_emod_right,Int.emod_eq_of_lt (by omega) (by omega)]
      rw [neg]
      omega
    · rw [Int.emod_eq_of_lt (by omega) (by omega)]
      omega

theorem equality (a b : Int) (ha : 0 ≤ a ∧ a < bound)
    (hb : 0 ≤ b ∧ b < bound) : (a-b)%prime=0 ↔ a=b := by
  have room : 3 * bound < prime := by decide
  by_cases h : a < b
  · rw [← Int.add_emod_right,Int.emod_eq_of_lt (by omega) (by omega)]
    omega
  · rw [Int.emod_eq_of_lt (by omega) (by omega)]
    omega

-- The original checked tick survives on every path. This includes
-- successful writes immediately before a failed increment.
theorem trim (i : Int) (hi : 0 ≤ i ∧ i < 2^32) :
    ((i-(2^32-1))%prime ≠ 0 ↔ i+1 < 2^32) ∧
    ((i-(2^32-1))%prime ≠ 0 → (i+1)%prime = i+1) := by
  rw [ne_eq, equality i _ (by unfold bound; omega) (by decide)]
  constructor
  · omega
  · intro _
    exact Int.emod_eq_of_lt (by omega) (by unfold prime; omega)

#print axioms Tail.Checks.compare
#print axioms Tail.Checks.equality
#print axioms Tail.Checks.trim
end Tail.Checks
