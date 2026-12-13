import Std

namespace Division

def p : Nat := 2 ^ 251 + 17 * 2 ^ 192 + 1
def bound : Nat := 2 ^ 128

-- Model the two reviewed instruction templates using canonical field representatives.
-- The witness values q and r are arbitrary. We never assume the DivMod hint is honest.
def common (x q r : Nat) : Prop :=
  q < bound ∧ r < bound ∧ (q * 12289 + r) % p = x

def gap (r : Nat) : Prop :=
  ∃ g : Nat, g < bound ∧ (r + 1 + g) % p = 12289

def shifted (r : Nat) : Prop :=
  (r + 340282366920938463463374607431768199167) % p < bound

theorem checks (r : Nat) (hr : r < bound) :
    (gap r ↔ r < 12289) ∧ (shifted r ↔ r < 12289) := by
  unfold gap shifted
  have noWrap : 2 * bound < p := by decide
  have shift : 340282366920938463463374607431768199167 + 12289 = bound := by decide
  rw [Nat.mod_eq_of_lt (show r + 340282366920938463463374607431768199167 < p by omega)]
  refine ⟨⟨?_, ?_⟩, by omega⟩
  · rintro ⟨g, hg, eq⟩
    rw [Nat.mod_eq_of_lt (show r + 1 + g < p by omega)] at eq
    omega
  · intro h
    refine ⟨12288 - r, by omega, ?_⟩
    rw [show r + 1 + (12288 - r) = 12289 by omega]
    decide

theorem exact_division (x q r : Nat) (hx : x < 2 ^ 32) :
    (common x q r ∧ (gap r ∨ shifted r)) ↔
    (q = x / 12289 ∧ r = x % 12289) := by
  have large : 2 ^ 32 < bound := by decide
  have fits : bound * 12290 < p := by decide
  constructor
  · rintro ⟨⟨hq, hr, eq⟩, check⟩
    have small : r < 12289 := check.elim (checks r hr).1.mp (checks r hr).2.mp
    clear check
    have noWrap := Nat.add_lt_add (Nat.mul_lt_mul_of_pos_right hq (show 0 < 12289 by decide)) hr
    have limit : bound * 12289 + bound < p := by decide
    rw [Nat.mod_eq_of_lt (Nat.lt_trans noWrap limit)] at eq
    omega
  · rintro ⟨rfl, rfl⟩
    have hr : x % 12289 < bound := by omega
    refine ⟨⟨by omega, hr, ?_⟩, Or.inr ((checks _ hr).2.mpr (by omega))⟩
    rw [show x / 12289 * 12289 + x % 12289 = x by omega]
    exact Nat.mod_eq_of_lt (by omega)

#print axioms exact_division
end Division
