-- Model i64_try_from_felt252 and i128_try_from_felt252 with arbitrary
-- hint flags and witnesses. A successful signed projection returns
-- the original field cell. Signed.unique gives its unique decoding.
namespace Signed.Totals.Projection
abbrev modulus := Checked.Reduction.P
abbrev bound := Checked.Reduction.W

def hit (r v : Nat) :=
  (v+r)%modulus < bound ∧
    (2*r = bound ∨ (v+(bound-r))%modulus < bound)

def miss (r a b v x y : Nat) :=
  y < bound ∧ (y+(bound-b))%modulus < bound ∧
  x < bound ∧ x ≠ bound-1 ∧
  v = (((x*a)%modulus+y)%modulus+r)%modulus

def admits (r a b v flag : Nat) :=
  if flag ≠ 0 then hit r v else ∃ x y, miss r a b v x y

theorem force_hit (r a b v flag : Nat) (cap : 2*r ≤ bound) (small : b ≤ bound)
    (split : a*(bound-2) + b = modulus-2*r)
    (ok : (v+r)%modulus < 2*r) :
    admits r a b v flag ↔ flag ≠ 0 := by
  have big : 2*bound < modulus := by decide
  unfold admits
  split
  · rename_i nz
    refine ⟨fun _ => nz, fun _ => ⟨by omega, Or.inr ?_⟩⟩
    rw [show v+(bound-r) = v+r+(bound-2*r) by omega,
        ← Nat.mod_add_mod (v+r) modulus (bound-2*r),
        Nat.mod_eq_of_lt (by omega : (v+r)%modulus+(bound-2*r)<modulus)]
    omega
  · rename_i zero
    constructor
    · rintro ⟨x,y,hy,fix,hx,notTop,e⟩
      rw [Nat.mod_eq_of_lt (by omega)] at fix
      have upper : x*a ≤ a*(bound-2) := by
        rw [Nat.mul_comm]
        exact Nat.mul_le_mul_left _ (by omega)
      have less : x*a+y+r < modulus := by omega
      rw [Nat.mod_add_mod (x*a) modulus y,Nat.mod_add_mod,Nat.mod_eq_of_lt less] at e
      rw [Nat.mod_eq_of_lt (by omega)] at ok
      omega
    · intro h
      contradiction

theorem canonical (r : Nat) (x : Int) (cap : 2*r ≤ bound)
    (ok : inside (width r) x) :
    ((x%P).toNat+r)%modulus = (x+r).toNat := by
  have big : 2*bound < modulus := by decide
  have eq : (modulus : Int) = P := by decide
  simp only [inside,width] at ok
  by_cases neg : x < 0
  · rw [← Int.add_emod_right x P, Int.emod_eq_of_lt (by omega) (by omega)]
    rw [show (x+P).toNat+r=(x+r).toNat+modulus by omega, Nat.add_mod_right,
        Nat.mod_eq_of_lt (by omega)]
  · rw [Int.emod_eq_of_lt (by omega) (by omega), Nat.mod_eq_of_lt (by omega)]
    omega

theorem projection (r a b flag : Nat) (x : Int)
    (cap : 2*r ≤ bound) (small : b ≤ bound)
    (split : a*(bound-2) + b = modulus-2*r)
    (ok : inside (width r) x) :
    (admits r a b (x%P).toNat flag ↔ flag ≠ 0) ∧ project r (x%P) = x := by
  have big : 2*bound < modulus := by decide
  have eq : (modulus : Int) = P := by decide
  refine ⟨force_hit _ _ _ _ _ cap small split ?_, Totals.projection _ _ (by omega) ok⟩
  rw [canonical _ _ cap ok]
  simp only [inside,width] at ok
  omega

#print axioms Signed.Totals.Projection.projection
end Signed.Totals.Projection
