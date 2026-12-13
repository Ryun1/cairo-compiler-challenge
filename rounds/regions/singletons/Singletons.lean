import Std

namespace Singletons
variable {V : Type} [DecidableEq V]

def diag (v : V) := (v, v)

-- front includes every parent key from both sides. After the seen
-- guard the remaining first occurrences are disjoint from front.
omit [DecidableEq V] in
theorem diagonal (left right : V → V) (front rest : List V)
    (a : ∀ v, v ∉ front → left v = v)
    (b : ∀ v, v ∉ front → right v = v)
    (new : ∀ v ∈ rest, v ∉ front) :
    ∀ v ∈ rest, (left v, right v) = diag v := by
  intro v hv
  simp [diag, a v (new v hv), b v (new v hv)]

-- Distinct later variables cannot be members of the same group.
omit [DecidableEq V] in
theorem unique (k : V → V × V) (rest : List V)
    (fresh : ∀ v ∈ rest, k v = diag v)
    {v w : V} (hv : v ∈ rest) (hw : w ∈ rest) (eq : k v = k w) :
    v = w := by
  rw [fresh v hv, fresh w hw] at eq
  exact congrArg Prod.fst eq

def members (k : V → V × V) (pair : V × V) (xs : List V) :=
  xs.filter (fun v => decide (k v = pair))

-- For existing groups this is an exact ordered extension, including
-- any resulting change to the minimum representative.
theorem existing (k : V → V × V) (pair : V × V) (front rest : List V)
    (fresh : ∀ v ∈ rest, k v = diag v) :
    members k pair (front ++ rest) =
      members k pair front ++ members diag pair rest := by
  unfold members
  rw [List.filter_append]
  congr 1
  apply List.filter_congr
  intro v h
  rw [fresh v h]

theorem one (v : V) (xs : List V) (distinct : xs.Nodup) :
    members diag (diag v) xs = if v ∈ xs then [v] else [] := by
  induction xs with
  | nil => simp [members]
  | cons x xs ih =>
    obtain ⟨first, tail⟩ := List.nodup_cons.mp distinct
    change List.filter _ (x :: xs) = _
    rw [List.filter_cons]
    by_cases eq : x = v
    · subst x
      have h := ih tail
      rw [ite_eq_right first] at h
      unfold members at h
      rw [ite_eq_left (by simp), ite_eq_left (by simp), h]
    · have neq : diag x ≠ diag v := fun h => eq (congrArg Prod.fst h)
      have h := ih tail
      unfold members at h
      simp [neq, h, Ne.symm eq]

theorem absent (k : V → V × V) (v : V) (xs : List V) (miss : diag v ∉ xs.map k) :
    members k (diag v) xs = [] := by
  induction xs with
  | nil => rfl
  | cons a xs ih =>
    have neq : k a ≠ diag v := by
      intro eq
      exact miss (List.mem_map.mpr ⟨a, by simp, eq⟩)
    have rest : diag v ∉ xs.map k := by
      intro h
      exact miss (by simp [h])
    change List.filter _ (a :: xs) = []
    rw [List.filter_cons, ite_eq_right (by simp [neq])]
    exact ih rest

theorem singleton (k : V → V × V) (front rest : List V)
    (fresh : ∀ v ∈ rest, k v = diag v) (distinct : rest.Nodup)
    (v : V) (seen : v ∈ rest) (new : diag v ∉ front.map k) :
    members k (diag v) (front ++ rest) = [v] := by
  have empty := absent k v front new
  rw [existing k _ front rest fresh, empty, one v rest distinct, ite_eq_left seen]
  rfl

-- The ordered set of appended groups is precisely the unseen
-- diagonal suffix, with no reordering or duplication.
def appendKeys (ks : List (V × V)) : List V → List (V × V)
  | [] => ks
  | v :: vs => appendKeys (if diag v ∈ ks then ks else ks ++ [diag v]) vs

def implicitKeys (ks : List (V × V)) (xs : List V) :=
  xs.filter (fun v => decide (diag v ∉ ks))

theorem order (ks : List (V × V)) (xs : List V) (distinct : xs.Nodup) :
    appendKeys ks xs = ks ++ (implicitKeys ks xs).map diag := by
  induction xs generalizing ks with
  | nil => simp [appendKeys, implicitKeys]
  | cons x xs ih =>
    obtain ⟨first, tail⟩ := List.nodup_cons.mp distinct
    rw [appendKeys, ih _ tail]
    by_cases old : diag x ∈ ks
    · simp [old, implicitKeys]
    have eq : implicitKeys (ks ++ [diag x]) xs = implicitKeys ks xs := by
      apply List.filter_congr
      intro y hy
      have neq : diag y ≠ diag x := by
        intro h
        have : y = x := congrArg Prod.fst h
        exact first (this ▸ hy)
      simp [neq]
    rw [ite_eq_right old, eq]
    simp [old, implicitKeys]

-- Existing intersection vectors retain their order. If the left root
-- has an implicit singleton, emit its unique (right, representative)
-- as the final pair. No identity is invented for a missing root.
def pairs (left : V) (rep : V × V → V) (ks : List (V × V)) :=
  ks.filterMap fun k => if k.1 = left then some (k.2, rep k) else none

theorem lookup (left : V) (rep : V × V → V) (ks : List (V × V)) (xs : List V)
    (distinct : xs.Nodup) (fixed : ∀ v ∈ xs, rep (diag v) = v) :
    pairs left rep (ks ++ xs.map diag) =
    pairs left rep ks ++ (if left ∈ xs then [(left,left)] else []) := by
  unfold pairs
  rw [List.filterMap_append]
  congr 1
  induction xs with
  | nil => simp
  | cons x xs ih =>
    obtain ⟨first, tail⟩ := List.nodup_cons.mp distinct
    have hit := fixed x (by simp)
    have rest := ih tail (fun v hv => fixed v (by simp [hv]))
    by_cases eq : x = left
    · subst x
      simp [diag] at hit
      simp [diag, hit, rest, first]
    · simp [diag, eq, Ne.symm eq, rest]

-- Combined observation. The prior group list may have arbitrary order
-- so long as it enumerates the parent-scan keys. The minimum function
-- only needs the elementary law that the minimum of [v] is v.
theorem query (left : V) (k : V → V × V) (front rest : List V)
    (ks : List (V × V)) (rep : V × V → V)
    (covers : ∀ p, p ∈ ks ↔ p ∈ front.map k)
    (distinct : rest.Nodup) (fresh : ∀ v ∈ rest, k v = diag v)
    (minOne : ∀ p v, members k p (front ++ rest) = [v] → rep p = v) :
    pairs left rep (appendKeys ks rest) =
    pairs left rep ks ++ (if left ∈ implicitKeys ks rest then [(left,left)] else []) := by
  rw [order ks rest distinct]
  apply lookup left rep ks (implicitKeys ks rest) (distinct.sublist List.filter_sublist)
  intro v hv
  obtain ⟨inTail, missing⟩ := List.mem_filter.mp hv
  apply minOne
  apply singleton k front rest fresh distinct v inTail
  intro mem
  exact of_decide_eq_true missing ((covers _).mpr mem)

#print axioms query
#print axioms diagonal
#print axioms unique
#print axioms existing
#print axioms singleton
#print axioms order
#print axioms lookup
end Singletons
