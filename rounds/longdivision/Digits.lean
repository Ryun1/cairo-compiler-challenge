-- Load after regions/commission/Ratio.lean.
namespace LongDivision
local notation "B" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

-- Two arbitrary pairs of quotient and remainder witnesses. Preserve the
-- modular semantics of both arithmetic operations between divisions.
def accepted (h l d qh c ql r : Nat) : Prop :=
  Ratio.constraints h d qh c ∧ Ratio.constraints (((c*B)%P+l)%P) d ql r

theorem digit (h l d : Nat) (lo : l<B) (nz : 0<d) :
    h%d*B+l < d*B := by
  have small := Nat.mod_lt h nz
  omega

theorem valid (h l d qh c ql r : Nat) (hi : h<B) (lo : l<B)
    (nz : 0<d) (small : d<2^122) :
    accepted h l d qh c ql r ↔
      qh=h/d ∧ c=h%d ∧ ql=(h%d*B+l)/d ∧ r=(h%d*B+l)%d := by
  have hb := digit h l d lo nz
  have fits : (h%d*B+l)/d < B := by
    rw [Nat.div_lt_iff_lt_mul nz, Nat.mul_comm B]
    exact hb
  have first : h/d < B := Nat.lt_of_le_of_lt (Nat.div_le_self _ _) hi
  unfold accepted
  rw [Ratio.checked _ _ _ _ nz small first]
  constructor
  · rintro ⟨⟨rfl,rfl⟩,second⟩
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt (by omega),Ratio.checked _ _ _ _ nz small fits] at second
    exact ⟨rfl,rfl,second⟩
  · rintro ⟨rfl,rfl,rfl,rfl⟩
    refine ⟨⟨rfl,rfl⟩,?_⟩
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt (by omega),Ratio.checked _ _ _ _ nz small fits]
    exact ⟨rfl,rfl⟩

theorem result (h l d qh c ql r : Nat) (hi : h<B) (lo : l<B)
    (nz : 0<d) (small : d<2^122) (ok : accepted h l d qh c ql r) :
    qh<B ∧ ql<B ∧ r<d ∧ qh*B+ql=(h*B+l)/d ∧ r=(h*B+l)%d := by
  obtain ⟨rfl,rfl,rfl,rfl⟩ := (valid _ _ _ _ _ _ _ hi lo nz small).mp ok
  have eq : h*B+l = (h%d*B+l) + d*(h/d*B) := by
    rw [←Nat.mul_assoc, Nat.add_right_comm (h%d*B), ←Nat.add_mul, Nat.mod_add_div]
  have tail := digit h l d lo nz
  refine ⟨Nat.lt_of_le_of_lt (Nat.div_le_self _ _) hi, ?_, Nat.mod_lt _ nz, ?_, ?_⟩
  · rw [Nat.div_lt_iff_lt_mul nz,Nat.mul_comm B]
    exact tail
  · rw [eq,Nat.add_mul_div_left _ _ nz,Nat.add_comm (h/d*B)]
  · rw [eq,Nat.add_mul_mod_self_left]

-- High-limb divisors use one existing u128 division. Keeping the
-- untouched low limb in the remainder is necessary for exactness.
theorem high (h l d : Nat) (lo : l<B) (nz : 0<d) :
    h/d=(h*B+l)/(d*B) ∧ h%d*B+l=(h*B+l)%(d*B) := by
  have eq : h*B+l = (h%d*B+l) + d*B*(h/d) := by
    rw [Nat.mul_right_comm d B, Nat.add_right_comm (h%d*B), ←Nat.add_mul, Nat.mod_add_div]
  have nonzero := Nat.mul_pos nz (by decide : 0<B)
  have rem := digit h l d lo nz
  rw [eq,Nat.add_mul_div_left _ _ nonzero,Nat.div_eq_of_lt rem,Nat.zero_add,
      Nat.add_mul_mod_self_left,Nat.mod_eq_of_lt rem]
  exact ⟨rfl,rfl⟩

theorem unit (x : Nat) : x/1=x ∧ x%1=0 := by omega
#print axioms valid
#print axioms result
#print axioms high
end LongDivision
