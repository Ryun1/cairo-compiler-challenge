import Std

namespace Names

inductive Kind where
  | libfunc
  | ty
  | function
deriving DecidableEq

abbrev Key := Kind × Nat
abbrev Render := Key → String
abbrev Cache := Key → Option String

-- Text on an input occurrence is a hint. Only the namespace and ID
-- determine the formatter's output for a fixed database revision.
abbrev Occurrence := Key × Option String

def valid (render : Render) (cache : Cache) : Prop :=
  ∀ k v, cache k = some v → v = render k

def emit (render : Render) (cache : Cache) : List Occurrence → List (Key × String)
  | [] => []
  | (k, _) :: tail =>
    match cache k with
    | some name => (k, name) :: emit render cache tail
    | none =>
      let name := render k
      let insert := fun j => if j = k then some name else cache j
      (k, name) :: emit render insert tail

theorem correct (render : Render) (xs : List Occurrence)
    (cache : Cache) (ok : valid render cache) :
    emit render cache xs = xs.map (fun x => (x.1, render x.1)) := by
  induction xs generalizing cache with
  | nil => rfl
  | cons x xs ih =>
    rcases x with ⟨k,hint⟩
    rw [emit,List.map_cons]
    cases found : cache k with
    | some v => simp [ok k v found, ih cache ok]
    | none =>
      simp only [List.cons.injEq, true_and]
      apply ih
      intro j v h
      by_cases eq : j = k
      · subst j
        simpa using h.symm
      · exact ok j v (by simpa [eq] using h)

-- Even for consecutive edits no prior revision's table can be used.
theorem fresh (render : Render) (xs : List Occurrence) :
    emit render (fun _ => none) xs = xs.map (fun x => (x.1, render x.1)) :=
  correct render xs _ (by simp [valid])

#print axioms fresh
end Names
