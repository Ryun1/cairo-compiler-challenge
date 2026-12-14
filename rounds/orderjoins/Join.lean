-- Load after order/Order.lean.
namespace OrderJoin
open OrderGuard

abbrev Env := Nat → Int
abbrev Rename := Nat → Nat

-- A simultaneous renaming, including variables untouched by this edge.
def follow (pred : Env) (back : Rename) : Env := fun v => pred (back v)

structure Edge where
  env : Env
  back : Rename
  strict : Bool

def edgeFact (x y : Nat) (e : Edge) :=
  Holds e.strict (e.env (e.back x)) (e.env (e.back y))

-- The query can return Strict only if every edge returned Strict.
theorem merge (es : List Edge) (x y : Nat)
    (all : ∀ e ∈ es, edgeFact x y e) (taken : Edge) (present : taken ∈ es) :
    Holds (es.all Edge.strict) (follow taken.env taken.back x)
      (follow taken.env taken.back y) := by
  have proof := all taken present
  unfold edgeFact at proof
  simp only [follow]
  cases h : es.all Edge.strict with
  | false =>
    cases t : taken.strict <;> simp [t,Holds] at proof ⊢ <;> omega
  | true =>
    have ht := List.all_eq_true.mp h taken present
    rwa [ht] at proof

-- A nested query may use another join or a dominating order path.
-- Unknown edges, budget exhaustion and absent operands give no derivation.
inductive Query : Env → Nat → Nat → Bool → Prop where
  | path (env : Env) (x y : Nat) (strict : Bool)
      (edges : Nat → Nat → Bool → Prop)
      (valid : ∀ i j b, edges i j b → Holds b (env i) (env j))
      (p : Path edges x y strict) : Query env x y strict
  | via (env : Env) (x y z : Nat) (s t : Bool)
      (left : Query env x y s) (right : Query env y z t) : Query env x z (s || t)
  | join (es : List Edge) (taken : Edge) (x y : Nat) (present : taken ∈ es)
      (inputs : ∀ e ∈ es, Query e.env (e.back x) (e.back y) e.strict) :
      Query (follow taken.env taken.back) x y (es.all Edge.strict)

theorem sound {env : Env} {x y : Nat} {b : Bool} (q : Query env x y b) :
    Holds b (env x) (env y) := by
  induction q with
  | path e _ _ _ _ valid p => exact OrderGuard.sound e valid p
  | via _ _ _ _ _ _ _ _ left right => exact OrderGuard.compose left right
  | join es t x y h _ ih => exact merge es x y ih t h

theorem subtract {α : Type} (env : Env) (x y : Nat) (ok err : α)
    (strict : Bool) (q : Query env y x strict) :
    diff (env x) (env y) ok err = ok := weak ok err (sound q)

theorem less {α : Type} (env : Env) (x y : Nat) (ok err : α)
    (q : Query env x y true) :
    diff (env x) (env y) ok err = err ∧ equal (env x) (env y) ok err = ok ∧
      equal (env y) (env x) ok err = ok := strict ok err (sound q)

theorem ties {α : Type} (env : Env) (x y : Nat) (no yes : α)
    (q : Query env x y false) (r : Query env y x false) :
    equal (env x) (env y) no yes = yes := OrderGuard.ties no yes (sound q) (sound r)

#print axioms merge
#print axioms sound
#print axioms subtract
#print axioms less
#print axioms ties
end OrderJoin
