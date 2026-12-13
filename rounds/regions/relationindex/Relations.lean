import Std

namespace Relations

variable {V R : Type}

-- Use insertion order, independent of hash distribution. A slot either
-- already contains the key or receives the new key at the end.
inductive Place (slots : List R) (r : R) : Nat → List R → Prop
  | reuse (i : Nat) (h : slots[i]? = some r) : Place slots r i slots
  | append : Place slots r slots.length (slots ++ [r])

theorem placed {xs ys : List R} {r : R} {i : Nat} (h : Place xs r i ys) :
    ys[i]? = some r ∧ ∀ (j : Nat) k, xs[j]? = some k → ys[j]? = some k := by
  cases h with
  | reuse _ h => exact ⟨h, fun _ _ x => x⟩
  | append =>
    refine ⟨List.getElem?_concat_length, ?_⟩
    intro j k old
    obtain ⟨hlt, _⟩ := List.getElem?_eq_some_iff.mp old
    rw [List.getElem?_append_left hlt]
    exact old

structure Maps (V R : Type) where
  slots : List R
  forward : R → Option V
  reverse : V → Option R
  index : V → Option Nat
  parents : V → Prop

structure Invariant (s : Maps V R) : Prop where
  agrees : ∀ v, s.reverse v = (s.index v).bind (s.slots[·]?)
  valid : ∀ v i, s.index v = some i → ∃ r, s.slots[i]? = some r
  covered : ∀ v r, s.reverse v = some r → s.forward r = some v ∨ s.parents v

theorem empty : Invariant (V := V) (R := R)
    ⟨[], fun _ => none, fun _ => none, fun _ => none, fun _ => False⟩ := by
  constructor <;> simp

-- Additional parent entries between insertions never invalidate coverage.
theorem unionOnly (s : Maps V R) (h : Invariant s) (p : V → Prop)
    (grow : ∀ v, s.parents v → p v) : Invariant {s with parents := p} := by
  exact ⟨h.agrees, h.valid, fun v r hr => (h.covered v r hr).imp_right (grow v)⟩

-- The only way to redirect an old output is by following a parent.
-- A sparse map returns the queried variable on a missing entry.
theorem redirected (parents : V → Prop) [DecidablePred parents] (find : V → V)
    (identityOnMissing : ∀ v, ¬parents v → find v = v)
    (v : V) (moved : v ≠ find v) : parents v := by
  by_cases missing : parents v
  · exact missing
  exact False.elim (moved (identityOnMissing v missing).symm)

section Update
variable [DecidableEq V] [DecidableEq R]

-- If a prior output is redirected by find, it must already have a parent.
-- No parent keys disappear. Updating a forward value never changes the slot.
def put (s : Maps V R) (r : R) (out : V) (i : Nat) (xs : List R) (p : V → Prop) :
    Maps V R where
  slots := xs
  forward k := if k = r then some out else s.forward k
  reverse v := if v = out then some r else s.reverse v
  index v := if v = out then some i else s.index v
  parents := p

theorem insert (s : Maps V R) (h : Invariant s)
    (r : R) (out : V) (i : Nat) (xs : List R) (p : V → Prop)
    (step : Place s.slots r i xs)
    (grow : ∀ v, s.parents v → p v)
    (redirect : ∀ v, s.forward r = some v → v ≠ out → p v) :
    Invariant (put s r out i xs p) := by
  obtain ⟨now, kept⟩ := placed step
  constructor
  · intro v
    by_cases eq : v = out
    · simp [put, eq, now]
    simp only [put, ite_eq_right eq, h.agrees]
    cases e : s.index v with
    | none => rfl
    | some j =>
      obtain ⟨k, hk⟩ := h.valid v j e
      exact hk.trans (kept j k hk).symm
  · intro v j hj
    by_cases eq : v = out
    · simp [put, eq] at hj
      exact ⟨r, hj ▸ now⟩
    simp only [put, ite_eq_right eq] at hj
    obtain ⟨k, hk⟩ := h.valid v j hj
    exact ⟨k, kept j k hk⟩
  · intro v k hk
    by_cases eq : v = out
    · simp [put, eq] at hk
      simp [put, eq, ← hk]
    simp only [put, ite_eq_right eq] at hk
    rcases h.covered v k hk with old | known
    · by_cases same : k = r
      · subst k
        exact Or.inr (redirect v old eq)
      exact Or.inl (by simp [put, same, old])
    exact Or.inr (grow v known)

end Update

-- Earlier part of the merge visits parent keys, forward relation inputs
-- and forward outputs. Each reverse output and its relation inputs are
-- therefore covered. The earlier part can contain both predecessor states.
def Scanned (s : Maps V R) (fields : R → List V) (seen : List V) : Prop :=
  (∀ v, s.parents v → v ∈ seen) ∧
  (∀ r v, s.forward r = some v → v ∈ seen) ∧
  (∀ r ∈ s.slots, ∀ v ∈ fields r, v ∈ seen)

theorem redundant {s : Maps V R} {fields : R → List V} {seen : List V}
    (h : Invariant s) (scan : Scanned s fields seen)
    (v : V) (r : R) (rev : s.reverse v = some r) :
    ∀ w ∈ v :: fields r, w ∈ seen := by
  intro w hw
  rcases List.mem_cons.mp hw with eq | field
  · subst w
    exact (h.covered v r rev).elim (scan.2.1 r v) (scan.1 v)
  rw [h.agrees] at rev
  cases hv : s.index v with
  | none => simp [hv] at rev
  | some i =>
    rw [hv] at rev
    exact scan.2.2 r (List.mem_of_getElem? (i := i) rev) w field

-- Once a variable is seen, the compiler does not touch the grouping
-- state again. This argument preserves the exact first-occurrence order.
theorem skip {S : Type} (step : S → V → S) (initial : S) (front tail : List V)
    (duplicate : ∀ v ∈ front, step (front.foldl step initial) v = front.foldl step initial)
    (included : ∀ v ∈ tail, v ∈ front) :
    (front ++ tail).foldl step initial = front.foldl step initial := by
  rw [List.foldl_append]
  induction tail with
  | nil => rfl
  | cons a rest ih =>
    rw [List.foldl_cons, duplicate a (included a (by simp))]
    exact ih (fun v hv => included v (by simp [hv]))

-- The old join enumerates the reverse maps of both inputs after the
-- shared scan. The same claim holds with arbitrary order or duplication.
def expanded (fields : R → List V) (pairs : List (V × R)) : List V :=
  pairs.flatMap (fun (v, r) => v :: fields r)

theorem suffix {s : Maps V R} {fields : R → List V} {seen : List V}
    (h : Invariant s) (scan : Scanned s fields seen) (pairs : List (V × R))
    (valid : ∀ pair ∈ pairs, s.reverse pair.1 = some pair.2) :
    ∀ v ∈ expanded fields pairs, v ∈ seen := by
  intro v hv
  obtain ⟨⟨a, b⟩, hab, member⟩ := List.mem_flatMap.mp hv
  exact redundant h scan a b (valid (a, b) hab) v member

theorem join {S : Type} (step : S → V → S) (initial : S) (front : List V)
    (duplicate : ∀ v ∈ front, step (front.foldl step initial) v = front.foldl step initial)
    (left right : Maps V R) (fields : R → List V)
    (l : Invariant left) (r : Invariant right)
    (ls : Scanned left fields front) (rs : Scanned right fields front)
    (xs ys : List (V × R))
    (validL : ∀ p ∈ xs, left.reverse p.1 = some p.2)
    (validR : ∀ p ∈ ys, right.reverse p.1 = some p.2) :
    (front ++ (expanded fields xs ++ expanded fields ys)).foldl step initial =
    front.foldl step initial := by
  apply skip step initial front _ duplicate
  intro v hv
  exact (List.mem_append.mp hv).elim (suffix l ls xs validL v) (suffix r rs ys validR v)

#print axioms redirected
#print axioms join
#print axioms placed
#print axioms empty
#print axioms unionOnly
#print axioms insert
#print axioms redundant
#print axioms skip
end Relations
