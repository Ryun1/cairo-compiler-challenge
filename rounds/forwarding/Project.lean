import Std
namespace Projection

-- A use site contains a variable and a block. Prefill may rename it
-- repeatedly. Visibility and ownership checks may decline any rename.
abbrev Key := Nat × Nat
abbrev Reps := Key → Nat
def root (r : Reps) (q : Key) : Key := (q.1,r q)
def project (r : Reps) (uses : Key → Prop) [DecidablePred uses] (q : Key) : Nat :=
  if uses q then r q else q.2

inductive Requested (r : Reps) (uses : Key → Prop) : Key → Prop where
  | original {q} (h : uses q) : Requested r uses q
  | moved {q} (h : Requested r uses q) : Requested r uses (root r q)

theorem answer (r : Reps) (uses : Key → Prop) [DecidablePred uses]
    (idem : ∀ q, r (root r q) = r q)
    (q : Key) (h : Requested r uses q) : project r uses q = r q := by
  cases h with
  | original use => simp [project,use]
  | @moved k _ =>
    unfold project
    split
    · rfl
    · exact (idem k).symm

-- A schedule may ask whether each proposed destination passes safety
-- checks. Both variants agree at every step, including repeated moves.
def advance (r : Reps) (q : Key) (allow : Key → Bool) : Key :=
  if allow (root r q) then root r q else q

def trace (r : Reps) (q : Key) : List (Key → Bool) → List Key
  | [] => [q]
  | f::fs => q :: trace r (advance r q f) fs

theorem sameTrace (r : Reps) (uses : Key → Prop) [DecidablePred uses]
    (idem : ∀ q, r (root r q) = r q) (q : Key) (h : Requested r uses q)
    (fs : List (Key → Bool)) :
    trace (project r uses) q fs = trace r q fs := by
  induction fs generalizing q with
  | nil => rfl
  | cons f fs ih =>
    have eq : root (project r uses) q = root r q := by
      simp only [root,answer r uses idem q h]
    simp only [trace, advance, eq]
    split
    · rw [ih _ (.moved h)]
    · rw [ih _ h]

-- Project only after complete propagation. For a deterministic state
-- transition the retained result is the map of all original exits.
def collect (step : σ → α → σ) (save : α → σ → β) (state : σ) : List α → List β
  | [] => []
  | a::rest =>
    let next := step state a
    save a next :: collect step save next rest

theorem exits (step : σ → α → σ) (save : α → σ → β) (state : σ) (order : List α) :
    collect step save state order =
      (collect step (fun a s => (a,s)) state order).map (fun x => save x.1 x.2) := by
  induction order generalizing state with
  | nil => rfl
  | cons a rest ih => simp only [collect,List.map_cons,ih]

#print axioms Projection.sameTrace
#print axioms Projection.exits
end Projection
