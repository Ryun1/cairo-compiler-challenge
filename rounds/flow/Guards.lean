import Std

namespace Guards

-- A visit records the selected arm and its payload together. The key includes
-- the concrete (monomorphized) operation and exact immutable SSA arguments.
variable {Key Payload Event Result : Type}

structure Visit (Key Payload : Type) where
  block : Nat
  key : Key
  result : Option Payload

abbrev Trace (Key Payload : Type) := List (Visit Key Payload)

def valid (run : Key → Option Payload) (path : Trace Key Payload) : Prop :=
  ∀ visit ∈ path, run visit.key = visit.result

def dominates (paths : Trace Key Payload → Prop) (arm : Visit Key Payload) : Prop :=
  ∀ path, paths path → arm ∈ path

-- Given a path to the second check, reuse the payload that was produced
-- at the first. The continuation can emit effects and fail with any result.
theorem reuse (run : Key → Option Payload) (paths : Trace Key Payload → Prop)
    (prior : Visit Key Payload) (current : Key)
    (same : prior.key = current) (dominatesAll : dominates paths prior)
    (actual : Trace Key Payload) (reaches : paths actual) (ok : valid run actual)
    (before : List Event) (after : Option Payload → List Event × Result) :
    (before ++ (after (run current)).1, (after (run current)).2) =
    (before ++ (after prior.result).1, (after prior.result).2) := by
  have h := ok prior (dominatesAll actual reaches)
  rw [same] at h
  rw [h]

theorem reverse_equality (a b : Int) :
    decide (a = b) = decide (b = a) := by
  simp [eq_comm]

-- A join reached via both arms provides no proof of either particular arm.
example (arm : Visit Key Payload) : ¬dominates (fun _ => True) arm := by
  intro h
  have absent := h [] trivial
  simp at absent

#print axioms reuse
#print axioms reverse_equality
end Guards
