-- Appended to Split.lean by residue.py.
namespace Split

theorem residue_correct (x q r hi lo d : Nat) (hx : x < 2^64)
    (hd : d = 135 ∨ d = 143) :
    accepts x q r d ∧ accepts r hi lo 128 ↔
      q = x / d ∧ r = x % d ∧ hi = r / 128 ∧ lo = r % 128 ∧
      hi ≤ 1 ∧ lo < 128 ∧ r = hi * 128 + lo := by
  rw [unique x q r d (by omega) (by omega) (by omega)]
  have bound : x % d < d := Nat.mod_lt x (by omega)
  constructor
  · rintro ⟨⟨h1,h2⟩,ok⟩
    have second := (unique r hi lo 128 (by omega) (by decide) (by decide)).mp ok
    omega
  · intro h
    exact ⟨⟨h.1,h.2.1⟩,(unique r hi lo 128 (by omega) (by decide) (by decide)).mpr (by omega)⟩

def residue (d : Nat) : List String :=
  group "[fp + -3]" "[fp + -3]" d 0 ++
  group "[ap + -3]" "[ap + -7]" 128 3 ++ finish 2 [4,5]

#print axioms residue_correct
end Split
