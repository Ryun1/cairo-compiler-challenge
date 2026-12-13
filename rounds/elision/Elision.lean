-- The domain is the unsigned integer interpretation of valid u128 cells.
-- The two components of each pair are always low limb first.
namespace Elision
abbrev W : Nat := 2^128
abbrev Pair := Nat × Nat

def value (x : Pair) : Nat := x.1 + x.2 * W
def wellFormed (x : Pair) := x.1 < W ∧ x.2 < W
def wide (x : Nat) : Pair := (x,0)

theorem widen_eq (x : Nat) : value (wide x) = x := by simp [value,wide]

def spec (x d q r : Pair) : Prop :=
  wellFormed q ∧ wellFormed r ∧ value r < value d ∧
  value x = value d * value q + value r

def narrow (x : Nat) (d : Pair) : Pair × Pair :=
  if d.2 ≠ 0 then (wide 0,wide x)
  else if d.1 = 1 then (wide x,wide 0)
  else (wide (x/d.1),wide (x%d.1))

theorem canonical (v : Pair) (small : value v < W) :
    v = wide (value v) := by
  rcases v with ⟨lo,hi⟩
  simp only [value] at small
  have : hi = 0 := by unfold W at small; omega
  simp [this, value, wide]

theorem floor (x : Nat) (d : Pair) (hx : x < W) :
    narrow x d = (wide (x/value d),wide (x%value d)) := by
  by_cases h : d.2 = 0
  · simp [narrow, h, value]
    intro h1
    simp [h1, Nat.mod_one]
  · have lt : x < value d := by unfold value; unfold W at hx ⊢; omega
    simp [narrow,h,Nat.div_eq_of_lt lt,Nat.mod_eq_of_lt lt]

-- Every accepted candidate is exactly the narrow computation, including
-- both high limbs. Conversely each emitted pair witnesses the wide spec.
theorem division (x : Nat) (d q r : Pair) (hx : x < W) (hd : 0 < value d) :
    spec (wide x) d q r ↔ (q,r) = narrow x d := by
  rw [floor _ _ hx]
  have qlt : x / value d < W := Nat.lt_of_le_of_lt (Nat.div_le_self ..) hx
  have rlt : x % value d < W := Nat.lt_of_le_of_lt (Nat.mod_le ..) hx
  constructor
  · rintro ⟨_,_,lt,eq⟩
    rw [widen_eq] at eq
    have parts : x / value d = value q ∧ x % value d = value r :=
      (Nat.div_mod_unique hd).mpr ⟨by rw [Nat.add_comm]; exact eq.symm,lt⟩
    rw [parts.1] at qlt
    rw [parts.2] at rlt
    rw [parts.1,parts.2]
    exact Prod.ext (canonical q qlt) (canonical r rlt)
  · intro h
    simp only [Prod.mk.injEq] at h
    rcases h with ⟨rfl,rfl⟩
    refine ⟨⟨qlt,show 0 < W by decide⟩,⟨rlt,show 0 < W by decide⟩,?_,?_⟩
    · rw [widen_eq]; exact Nat.mod_lt x hd
    · rw [widen_eq,widen_eq,widen_eq]; exact (Nat.div_add_mod x (value d)).symm

theorem zeroProduct (x y : Nat) (hz : x=0 ∨ y=0) :
    (x*y / W, x*y % W) = (0,0) := by
  rcases hz with rfl|rfl <;> simp

-- Two real preconditions. Ignoring a high limb changes the result, and
-- replacing an unrestricted runtime zero by NonZero loses its failure.
example : ¬ spec (7,1) (3,0) (wide 2) (wide 1) := by unfold spec wellFormed; decide +kernel
example : ¬ spec (wide 7) (0,0) (wide 0) (wide 7) := by unfold spec wellFormed; decide +kernel
example : ¬ spec (wide 7) (3,1) (wide 2) (wide 1) := by unfold spec wellFormed; decide +kernel

#print axioms division
#print axioms zeroProduct
end Elision
