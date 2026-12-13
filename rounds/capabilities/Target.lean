-- Append after induction/Guard.lean and partition/Partition.lean.
namespace Target
open Guard

structure Caps where
  cast : Bool
  split : Bool
  narrow : Bool

def expose (t : Caps) (a b : Nat) : Bool × Bool :=
  if !t.cast then (false, false)
  else if t.split then (decide (a ≠ 0), decide (b ≠ 0))
  else if t.narrow then (decide (a ≠ 0 ∧ a ≥ b), decide (b > a))
  else (false, false)

-- The coverage objective counts dominated use blocks on each side.
-- It is an upper bound on opportunities, not a gas prediction.
def score (p : Bool × Bool) (a b : Nat) : Nat :=
  (if p.1 then a else 0) + (if p.2 then b else 0)

theorem coverage (t : Caps) (a b : Nat) :
    score (expose t a b) a b =
      if !t.cast then 0 else if t.split then a+b else if t.narrow then max a b else 0 := by
  rcases t with ⟨c,s,d⟩
  cases c <;> cases s <;> cases d <;> simp [score, expose]
  all_goals repeat first | split | omega

inductive Plan where | original | castLow | castHigh | constrain
  deriving DecidableEq

def finish (t : Caps) (l h : Bool) : Plan :=
  if !l && !h then .original
  else if (l && h) || !t.narrow then .constrain
  else if h then .castHigh else .castLow

def legal (t : Caps) (l h : Bool) : Plan → Prop
  | .original => l = false ∧ h = false
  | .castLow => t.cast ∧ t.narrow ∧ l ∧ !h
  | .castHigh => t.cast ∧ t.narrow ∧ h ∧ !l
  | .constrain => t.cast ∧ t.split ∧ (l ∨ h)

-- Demand can only shrink between planning and emission. A dual witness
-- can still serve one live arm when a directional cast is unavailable.
theorem available (t : Caps) (a b : Nat) (l h : Bool)
    (hl : l → (expose t a b).1) (hh : h → (expose t a b).2) :
    legal t l h (finish t l h) := by
  rcases t with ⟨c,s,d⟩
  cases c <;> cases s <;> cases d <;> cases l <;> cases h <;>
    simp_all [expose, finish, legal] <;> omega

-- A retained original comparison is modeled directly by its source predicate.
-- For each optimized comparison admit any field witness satisfying the CASM.
def edge (p : Plan) (lt : Bool) (x b : Nat) : Prop :=
  match p with
  | .original => (lt = true ↔ x < b)
  | .castLow | .castHigh => ∃ r, cert lt x b r
  | .constrain => ∃ r, Partition.certificate lt x b r

theorem exact (p : Plan) (lt : Bool) (x b : Nat) (hx : x < R) (hb : b ≤ R) :
    edge p lt x b ↔ (lt = true ↔ x < b) := by
  cases p <;> simp [edge, fun r => Partition.equivalent lt x b r hx hb,
    fun r => split_exact lt x b r hx hb]

-- Varying the materialization bound can veto a rewrite but never bypass
-- the independent signature and arithmetic checks.
def select (cast allowed valid : Bool) (steps checked : Nat) : Bool :=
  valid && cast && allowed && decide (steps < checked)

theorem dominates (cast allowed valid : Bool) (steps checked : Nat)
    (h : select cast allowed valid steps checked) :
    valid ∧ cast ∧ allowed ∧ steps < checked ∧ 0 < (1 : Nat) := by
  simp [select] at h
  exact ⟨h.1.1.1, h.1.1.2, h.1.2, h.2, by decide⟩

end Target

#print axioms Target.coverage
#print axioms Target.available
#print axioms Target.exact
#print axioms Target.dominates
