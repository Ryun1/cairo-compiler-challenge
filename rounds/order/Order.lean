-- Integer interpretation of a dominating order edge. The environment
-- binds SSA identifiers on the path being executed.
namespace OrderGuard

def Holds (strict : Bool) (x y : Int) : Prop :=
  if strict then x < y else x ≤ y

theorem compose {s t : Bool} {x y z : Int} (l : Holds s x y) (r : Holds t y z) :
    Holds (s || t) x z := by
  cases s <;> cases t <;> simp [Holds] at * <;> omega

inductive Path (edge : Nat → Nat → Bool → Prop) : Nat → Nat → Bool → Prop
  | refl (x : Nat) : Path edge x x false
  | extend {x y z s t} (p : Path edge x y s) (e : edge y z t) :
      Path edge x z (s || t)

theorem sound {edge : Nat → Nat → Bool → Prop} {x y : Nat} {s : Bool}
    (env : Nat → Int) (facts : ∀ i j b, edge i j b → Holds b (env i) (env j))
    (p : Path edge x y s) : Holds s (env x) (env y) := by
  induction p with
  | refl => simp [Holds]
  | extend _ e ih => exact compose ih (facts _ _ _ e)

-- Any continuation, including effects and panic, may be selected.
-- It does not depend on the discarded difference.
def diff {α : Type} (x y : Int) (ok err : α) := if y ≤ x then ok else err
def equal {α : Type} (x y : Int) (no yes : α) := if x = y then yes else no

theorem strict {α : Type} {x y : Int} (a b : α) (p : Holds true x y) :
    diff x y a b = b ∧ equal x y a b = a ∧ equal y x a b = a := by
  simp [Holds] at p
  simp [diff, equal, Int.not_le.mpr p, Int.ne_of_lt p, Ne.symm (Int.ne_of_lt p)]

theorem weak {α : Type} {s : Bool} {x y : Int} (a b : α) (p : Holds s y x) :
    diff x y a b = a := by
  have h : y ≤ x := by cases s <;> simp [Holds] at p <;> omega
  simp [diff,h]

theorem ties {α : Type} {x y : Int} (a b : α)
    (p : Holds false x y) (q : Holds false y x) : equal x y a b = b := by
  simp [Holds] at p q
  have h : x = y := by omega
  simp [equal,h]

theorem unsigned {x y modulus : Int} (a : 0 ≤ x) (b : x < modulus)
    (c : 0 ≤ y) (d : y < modulus) :
    (x + y < modulus → x ≤ x + y ∧ y ≤ x + y) ∧
    (modulus ≤ x + y → x + y - modulus < x ∧ x + y - modulus < y) ∧
    (y ≤ x → x - y ≤ x) ∧
    (x < y → x < x + modulus - y) := by omega

#print axioms sound
#print axioms strict
#print axioms weak
#print axioms ties
#print axioms unsigned
end OrderGuard
