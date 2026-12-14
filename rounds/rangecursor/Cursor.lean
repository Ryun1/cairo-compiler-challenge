-- After regions/advance/Advance.lean.
namespace RangeCursor
open Advance

variable {A B State Result : Type}

-- Each invocation can have observable effects before either read.
-- The right span need not be read if the left read or an intervening
-- call fails. The output includes any recorded effects.
variable (process : Nat → Option A → Option B → State → Step State Result)
variable (finish : State → Result) (endAt : Nat)

def step (i : Nat) (x : Option A) (y : Option B) (s : State) : Step State Result :=
  if i < endAt then process i x y s else .stop (finish s)

theorem guarded (xs : List A) (ys : List B) (s : State) (fuel : Nat) :
    indexed (step process finish endAt) endAt fuel xs ys 0 s =
    advanced (step process finish endAt) endAt fuel xs ys 0 s :=
  closed _ _ _ _ _ _

theorem progress (i : Nat) (x : Option A) (y : Option B) (s t : State)
    (h : step process finish endAt i x y s = .recur t) : i < endAt := by
  simp only [step] at h
  split at h
  · assumption
  · contradiction

-- Successful reads must precede each recursive call.
inductive Visits (limit l r : Nat) : Nat → Prop
  | entry : Visits limit l r 0
  | next {i} : Visits limit l r i → i < limit → i < l → i < r → Visits limit l r (i+1)

theorem cursor {limit l r i : Nat} (h : Visits limit l r i) :
    i ≤ limit ∧ i ≤ l ∧ i ≤ r := by
  cases h <;> omega

theorem read {limit l r i : Nat} (h : Visits limit l r i)
    (base stride : Nat) (width : stride > 0) :
    (base+i*stride ≠ base+l*stride ↔ i < l) ∧
    (base+i*stride)+stride = base+(i+1)*stride :=
  address base stride l i width (cursor h).2.1

#print axioms guarded
#print axioms progress
#print axioms cursor
#print axioms read
end RangeCursor
