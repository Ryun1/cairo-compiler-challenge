-- Load after ../Elision.lean. W is 2^128. Scalar assertions are in
-- Cairo's field and checked RC values are unsigned integers below W.
namespace Elision
abbrev P : Nat := 2^251 + 17*2^192 + 1
abbrev Half : Nat := 2^64

-- Flattening preserves all ordinary slots and removes known zeros.
-- A widened slot carries a genuine narrow value with an unsigned bound.
inductive Slot where
  | zero
  | plain (v : Nat)
  | widen (n : Nat) (v : Fin n) (fits : n ≤ W)

def Slot.source : Slot → Nat
  | .zero => 0
  | .plain v => v
  | .widen _ v _ => v.val

def flatten : List Slot → List Nat
  | [] => []
  | .zero :: tail => flatten tail
  | .plain v :: tail => v :: flatten tail
  | .widen _ v _ :: tail => v.val :: flatten tail

def reconstruct : List Slot → List Nat → Option (List Nat)
  | [], [] => some []
  | .zero :: tail, args => (reconstruct tail args).map (0 :: ·)
  | .plain _ :: tail, v :: args => (reconstruct tail args).map (v :: ·)
  | .widen n _ _ :: tail, v :: args =>
    if v < n then (reconstruct tail args).map (v % W :: ·) else none
  | _, _ => none

theorem layout (slots : List Slot) :
    reconstruct slots (flatten slots) = some (slots.map Slot.source) := by
  induction slots with
  | nil => rfl
  | cons arg tail ih =>
    cases arg with
    | zero | plain => simp [flatten, reconstruct, ih, Slot.source]
    | widen n v h =>
      have lt := Nat.lt_of_lt_of_le v.isLt h
      simp [flatten, reconstruct, ih, Slot.source, v.isLt, Nat.mod_eq_of_lt lt]

theorem productBound (x y : Nat) (hx : x < Half) (hy : y < Half) : x*y < W := by
  apply Nat.lt_of_le_of_lt (Nat.mul_le_mul (Nat.le_pred_of_lt hx) (Nat.le_pred_of_lt hy))
  decide +kernel

-- At AP entry the new cells are the product, q, r, shifted r and q*100.
-- The hint's outputs q and r may be arbitrary. The three RC constraints
-- and two equalities determine them. The return is (RC+3, Ok, q, 0).
def accepts (x y q r bump mul : Nat) : Prop :=
  r < W ∧ (r + bump) % P < W ∧ q < W ∧ (x*y) % P = ((q*mul)%P + r)%P

theorem noWrap (x y q r : Nat) (hx : x < Half) (hy : y < Half)
    (hq : q < W) (hr : r < W) :
    accepts x y q r (W-100) 100 ↔ r < 100 ∧ x*y = 100*q + r := by
  have hp := productBound x y hx hy
  unfold accepts
  unfold W P at *
  rw [Nat.mod_eq_of_lt (by omega : r + (2^128-100) < _),
      Nat.mod_eq_of_lt (by omega : x*y < _),
      Nat.mod_eq_of_lt (by omega : q*100 < _),
      Nat.mod_eq_of_lt (by omega : q*100+r < _)]
  omega

theorem extracted (x y q r : Nat) (hx : x < Half) (hy : y < Half) :
    accepts x y q r (W-100) 100 ↔ q = x*y/100 ∧ r = x*y%100 := by
  have hp := productBound x y hx hy
  constructor
  · intro h
    obtain ⟨hr, hq⟩ := (noWrap x y q r hx hy h.2.2.1 h.1).mp h
    have hqr : x*y/100 = q ∧ x*y%100 = r :=
      (Nat.div_mod_unique (by decide : 0 < 100)).mpr ⟨by omega,hr⟩
    exact ⟨hqr.1.symm,hqr.2.symm⟩
  · rintro ⟨rfl,rfl⟩
    apply (noWrap _ _ _ _ hx hy (Nat.lt_of_le_of_lt (Nat.div_le_self ..) hp)
      (Nat.lt_of_le_of_lt (Nat.mod_le ..) hp)).mpr
    exact ⟨Nat.mod_lt _ (by decide), (Nat.div_add_mod ..).symm⟩

-- Without the shifted remainder check a forged division could satisfy
-- q*100 + r = x*y with r = 100. Dropping a wider input is also invalid.
example : ¬ accepts 10 10 0 100 (W-100) 100 := by unfold accepts; decide +kernel
example : ¬ Half*Half < W := by decide +kernel

#print axioms layout
#print axioms extracted
end Elision
