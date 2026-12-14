-- Concatenate after order/Order.lean. Each input denotes the exact
-- signed or unsigned mathematical value on this path.
namespace Translated
open OrderGuard

def applyOp (sub : Bool) (a b : Int) := if sub then a-b else a+b

-- A pair of comparisons, either strict or weak, yields a comparison
-- of the exact results. The direction of the right pair reverses
-- for a debit. Strictness in either input is sufficient.
theorem product (a b c d x y : Int) (sub s t : Bool)
    (hx : x = applyOp sub a b) (hy : y = applyOp sub c d)
    (l : Holds s a c) (r : if sub then Holds t d b else Holds t b d) :
    Holds (s || t) x y := by
  cases sub <;> cases s <;> cases t <;> simp [Holds,applyOp] at * <;> omega

theorem swap (c d : Int) : applyOp false c d = applyOp false d c := by
  simp [applyOp,Int.add_comm]

-- Both directions matter. A later comparison of transformed results may
-- supply a new order of their arguments. There is no cancellation rule
-- for distinct bases even if their inferred intervals are identical.
theorem commonRight (a b c x y : Int) (sub s : Bool)
    (hx : x = applyOp sub a c) (hy : y = applyOp sub b c) :
    Holds s x y ↔ Holds s a b := by
  cases sub <;> cases s <;> simp [Holds,applyOp] at * <;> omega

theorem commonLeft (a b c x y : Int) (sub s : Bool)
    (hx : x = applyOp sub c a) (hy : y = applyOp sub c b) :
    Holds s x y ↔ if sub then Holds s b a else Holds s a b := by
  cases sub <;> cases s <;> simp [Holds,applyOp] at * <;> omega

-- The two original checked computations are retained in order. Only
-- the continuation after both successes is simplified.
def checked {T : Type} (lo hi v : Int) (failure : T) (success : Int → T) :=
  if lo ≤ v ∧ v ≤ hi then success v else failure

theorem preserve {T : Type} (lo hi a b c d : Int) (sub s t : Bool)
    (l : Holds s a c) (r : if sub then Holds t d b else Holds t b d)
    (first second : T) (f g : Int → Int → T)
    (same : ∀ x y, Holds (s || t) x y → f x y = g x y) :
    checked lo hi (applyOp sub a b) first
      (fun x => checked lo hi (applyOp sub c d) second (f x)) =
    checked lo hi (applyOp sub a b) first
      (fun x => checked lo hi (applyOp sub c d) second (g x)) := by
  have h := same _ _ (product a b c d _ _ sub s t rfl rfl l r)
  simp only [checked,h]

-- A wrapped value is a concrete counterexample to unguarded translation.
example : (0 : Nat) < 1 ∧ ¬((255 + 0) % 256 < (255 + 1) % 256) := by decide

#print axioms product
#print axioms swap
#print axioms commonRight
#print axioms commonLeft
#print axioms preserve
end Translated
