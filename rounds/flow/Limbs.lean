import Std

namespace Limbs

-- Consecutive applications of the quotient and remainder bound. Both
-- outputs of the first operation may still be used at their old width.
theorem chain (x limit d e : Nat) (hx : x ≤ limit) (hd : 1 < d) (he : 1 < e) :
    (x / d) / e ≤ (limit / d) / e ∧
    (x % d) / e ≤ (d - 1) / e ∧
    (x / d) % e ≤ e - 1 ∧ (x % d) % e ≤ e - 1 := by
  have hr := Nat.mod_lt x (show 0 < d by omega)
  have he' : 0 < e := by omega
  exact ⟨Nat.div_le_div_right (Nat.div_le_div_right hx),
    Nat.div_le_div_right (by omega), Nat.le_sub_one_of_lt (Nat.mod_lt _ he'),
    Nat.le_sub_one_of_lt (Nat.mod_lt _ he')⟩

#print axioms chain
end Limbs
