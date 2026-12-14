-- After order/Order.lean and orderjoins/Join.lean.
namespace CombinedOrder
open OrderGuard

def Valid (x y : Int) : Option Bool → Prop
  | none => True
  | some b => Holds b x y

theorem prefer (x y : Int) (a b : Option Bool)
    (p : Valid x y a) (q : Valid x y b) :
    Valid x y (a.or b) := by
  cases a <;> assumption

-- false = first branch, true = second branch. Strict and weak
-- proofs can have different origins, but share the very same inputs.
def select (eq : Bool) (xy yx : Option Bool) : Option Bool :=
  if xy = some true then some (!eq)
  else if !eq || yx == some true then yx.map (fun _ => false)
  else (xy.bind (fun _ => yx)).map (fun _ => true)

def go (eq : Bool) (x y : Int) {T : Type} (a b : T) :=
  if eq then equal x y a b else diff x y a b

theorem selected (x y : Int) (xy yx : Option Bool) (eq chosen : Bool)
    (p : Valid x y xy) (q : Valid y x yx)
    (h : select eq xy yx = some chosen)
    {T : Type} (a b : T) :
    go eq x y a b = if chosen then b else a := by
  rcases xy with _|(_|_) <;> rcases yx with _|(_|_) <;> cases eq <;>
    simp [select,Valid,Holds] at h p q <;> subst chosen <;>
    simp only [go,equal,diff,Bool.false_eq_true,ite_true,ite_false] <;> split <;> first | rfl | omega

#print axioms prefer
#print axioms selected
end CombinedOrder
