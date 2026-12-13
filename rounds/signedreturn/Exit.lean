-- Load after Signed.lean and Joins.lean.
namespace SignedReturn
open Signed

-- An observer can inspect the original full-width value and use the
-- foreign result directly in a narrower computation. Preserve the
-- other return values and the complete trace of the selected exit.
def deliver (ty wide : Range) (x : Int) (extra : α) (trace : β)
    (next : Int → Int → α → β → γ) : Option γ := do
  let .value n := checked ty x | none
  let .value w := checked wide n | none
  return next n w extra trace

theorem identityCast (ty : Range) (x : Int) (mem : inside ty x) :
    checked ty x = .value x := by
  unfold checked
  simp [Int.not_lt.mpr mem.1, Int.not_lt.mpr mem.2]

theorem oneExit (ty wide : Range) (x : Int) (extra : α) (trace : β)
    (next : Int → Int → α → β → γ)
    (resident : inside ty x) (safe : subset ty wide) :
    deliver ty wide x extra trace next = some (next x x extra trace) := by
  have hw : inside wide x := by
    simp only [inside,subset] at *
    omega
  simp [deliver, identityCast ty x resident, identityCast wide x hw]

theorem allExits (head wide : Range) (tail : List Range) (x : Int) (extra : α) (trace : β)
    (next : Int → Int → α → β → γ)
    (edge : ∃ src ∈ head :: tail, inside src x)
    (safe : subset (merge head tail) wide) :
    inside (merge head tail) x ∧
    deliver (merge head tail) wide x extra trace next = some (next x x extra trace) := by
  have inUnion := cover head tail x edge
  exact ⟨inUnion,oneExit _ _ _ _ _ _ inUnion safe⟩

-- Even a negative value has exactly one signed representative. There
-- is no analogous coercion to a nonnegative unsigned witness.
theorem recover (head wide : Range) (tail : List Range) (x y : Int)
    (edge : ∃ src ∈ head :: tail, inside src x)
    (safe : subset (merge head tail) wide)
    (width : subset wide ⟨-(2^127),2^127-1⟩)
    (typed : inside wide y) (eq : y%P=x%P) : y=x := by
  have := cover head tail x edge
  simp only [inside,subset] at *
  exact unique y x (by omega) (by omega) eq

#print axioms SignedReturn.allExits
#print axioms SignedReturn.recover
end SignedReturn
