import Std

namespace Policy

structure Size where
  sierra : Nat
  casm : Nat
deriving DecidableEq

def fits (a b : Size) : Prop := a.sierra ≤ b.sierra ∧ a.casm ≤ b.casm
instance (a b : Size) : Decidable (fits a b) := by unfold fits; infer_instance

def select (w s budget : Size) : Option Size :=
  if fits w budget then
    if fits s budget ∧ fits s w ∧ s ≠ w then some s else some w
  else if fits s budget then some s else none

theorem complete (w s budget : Size) :
    select w s budget = none ↔ ¬ fits w budget ∧ ¬ fits s budget := by
  unfold select
  split <;> split <;> simp_all

theorem feasible (w s budget chosen : Size)
    (selected : select w s budget = some chosen) :
    (chosen = w ∨ chosen = s) ∧ fits chosen budget ∧ (fits w budget → fits chosen w) := by
  have reflexive : fits w w := ⟨Nat.le_refl _, Nat.le_refl _⟩
  unfold select at selected
  split at selected <;> split at selected <;> simp_all

-- No other feasible alternative dominates the selected output.
theorem minimal (w s budget chosen other : Size)
    (selected : select w s budget = some chosen)
    (alternate : other = w ∨ other = s)
    (ok : fits other budget) (better : fits other chosen) :
    chosen = other := by
  have anti : ∀ a b, fits a b → fits b a → a = b := by
    intro a b hab hba
    cases a; cases b
    simp only [fits] at hab hba
    simp only [Size.mk.injEq]
    omega
  obtain ⟨_,_,bounded⟩ := feasible w s budget chosen selected
  rcases alternate with rfl | rfl
  · exact anti _ _ (bounded ok) better
  unfold select at selected
  split at selected
  · split at selected
    · exact (Option.some.inj selected).symm
    · next h =>
        obtain rfl := Option.some.inj selected
        by_cases neq : w = other
        · exact neq
        exact False.elim (h ⟨ok,better,Ne.symm neq⟩)
  · simp at selected
    exact selected.symm

#print axioms complete
#print axioms feasible
#print axioms minimal
end Policy
