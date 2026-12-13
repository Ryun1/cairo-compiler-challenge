-- Checked immediately after ../Elision.lean. The continuations can encode
-- any observation, including panic payloads or traces. Their CFG locations
-- and effects must be preserved by the transformation.
namespace Elision

def runWide (x d : Pair) (zero : Prop) (next : Pair → Pair → Prop) : Prop :=
  if value d = 0 then zero else ∃ q r, spec x d q r ∧ next q r

def runNarrow (x d : Nat) (zero : Prop) (next : Pair → Pair → Prop) : Prop :=
  if d = 0 then zero else next (wide (x/d)) (wide (x%d))

theorem guarded (x d : Nat) (hx : x < W) (zero : Prop) (next : Pair → Pair → Prop) :
    runWide (wide x) (wide d) zero next ↔ runNarrow x d zero next := by
  unfold runWide runNarrow
  rw [widen_eq]
  by_cases hd : d = 0
  · simp [hd]
  rw [ite_eq_right hd, ite_eq_right hd]
  have positive : 0 < value (wide d) := by rw [widen_eq]; exact Nat.pos_of_ne_zero hd
  simp only [division _ _ _ _ hx positive, floor _ _ hx, widen_eq, Prod.mk.injEq]
  constructor
  · rintro ⟨q,r,⟨rfl,rfl⟩,h⟩
    exact h
  · intro h
    exact ⟨_,_,⟨rfl,rfl⟩,h⟩

-- A discarded high bit can turn a successful computation into zero failure.
example : runWide (wide 7) (0,1) False (fun q r => q = wide 0 ∧ r = wide 7) ∧
    ¬ runNarrow 7 0 False (fun q r => q = wide 0 ∧ r = wide 7) := by
  refine ⟨?_, by simp [runNarrow]⟩
  rw [runWide, ite_eq_right (by decide +kernel)]
  exact ⟨wide 0, wide 7, by unfold spec wellFormed; decide +kernel, rfl, rfl⟩

#print axioms guarded
end Elision
