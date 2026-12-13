namespace Numerals

abbrev B : Nat := 2^128
abbrev P : Nat := 2^251 + 17*2^192 + 1

-- Raw signed constants are reduced before splitting.
def representative (x : Int) : Nat := (x % (P : Int)).toNat

inductive Result where
  | narrow (low : Nat)
  | wide (high low : Nat)
  deriving DecidableEq

def split (x : Nat) : Result :=
  if x/B = 0 then .narrow (x%B) else .wide (x/B) (x%B)

def accepts (x : Nat) : Result → Prop
  | .narrow low => low < B ∧ x = low
  | .wide high low => 0 < high ∧ high < B ∧ low < B ∧ x = high*B + low

-- Both soundness and uniqueness include the branch choice, the
-- non-zero high limb on the wide edge, and limb ordering.
theorem canonical (raw : Int) (result : Result) :
    accepts (representative raw) result ↔ result = split (representative raw) := by
  have bound : representative raw < P := by
    have := Int.emod_lt_of_pos raw (show (P : Int) > 0 by decide)
    unfold representative
    unfold P at *
    omega
  generalize representative raw = x at *
  unfold split
  cases result <;> simp only [accepts] <;> split <;> simp <;>
    unfold B P at * <;> omega

-- u256 stores low first, opposite to the wide edge of the primitive.
def words (raw : Int) : List Nat :=
  match split (representative raw) with
  | .narrow low => [low,0]
  | .wide high low => [low,high]

theorem reassemble (raw : Int) (low high : Nat) (h : words raw = [low,high]) :
    low < B ∧ high < B ∧ low + B*high = representative raw := by
  have ok := (canonical raw (split (representative raw))).mpr rfl
  unfold words at h
  cases hs : split (representative raw) <;>
    simp [hs, accepts] at * <;> unfold B at * <;> omega

#print axioms canonical
#print axioms reassemble
end Numerals

namespace Numerals

-- The hint may supply arbitrary canonical field cells q,r. The admitted
-- values follow from the three range checks and the multiply-add.
def digits (x q r bump mul : Nat) : Prop :=
  r < B ∧ (r + bump) % P < B ∧ q < B ∧ x = ((q*mul)%P + r)%P

theorem fixedRadix (x d q r : Nat) (hx : x < B) (hd : 2 ≤ d) (hu : d ≤ 36) :
    digits x q r (B-d) d ↔ q = x/d ∧ r = x%d := by
  have hd' : 0 < d := by omega
  have noWrap (hq : q < B) (hr : r < B) :
      digits x q r (B-d) d ↔ r < d ∧ x = d*q + r := by
    have hmul := Nat.mul_le_mul_left q hu
    unfold digits
    unfold P B at *
    rw [Nat.mod_eq_of_lt (by omega : r + (2^128-d) < _),
        Nat.mod_eq_of_lt (by omega : q*d < _),
        Nat.mod_eq_of_lt (by omega : q*d+r < _), Nat.mul_comm q d]
    omega
  constructor
  · intro h
    obtain ⟨hr,hv⟩ := (noWrap h.2.2.1 h.1).mp h
    have h : x/d = q ∧ x%d = r := (Nat.div_mod_unique hd').mpr ⟨by omega,hr⟩
    exact ⟨h.1.symm,h.2.symm⟩
  · rintro ⟨rfl,rfl⟩
    apply (noWrap (Nat.lt_of_le_of_lt (Nat.div_le_self ..) hx)
      (Nat.lt_of_le_of_lt (Nat.mod_le ..) hx)).mpr
    exact ⟨Nat.mod_lt _ hd', (Nat.div_add_mod ..).symm⟩

-- Distinct forged witnesses if each check is dropped in turn.
example : (P-1 + (B-10)) % P < B ∧ 1 < B ∧
    9 = ((1*10)%P + (P-1))%P ∧ ¬P-1 < B := by decide +kernel
example : 10 < B ∧ 0 < B ∧ 10 = ((0*10)%P + 10)%P ∧ ¬(10 + (B-10))%P < B :=
  by decide +kernel
example : P%10 < B ∧ ((P%10) + (B-10))%P < B ∧
    0 = (((P/10)*10)%P + (P%10))%P ∧ ¬P/10 < B := by decide +kernel

#print axioms fixedRadix
end Numerals
