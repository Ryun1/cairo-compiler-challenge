import Std

namespace Terminal

-- A valid finite forest may have long chains. Root labels are constant
-- on each parent edge, and every nontrivial edge decreases rank.
structure Forest {V : Type} (parent root : V → V) (rank : V → Nat) : Prop where
  labelled : ∀ x, root (parent x) = root x
  decreases : ∀ x, parent x ≠ x → rank (parent x) < rank x
  fixes : ∀ x, parent x = x → root x = x

variable {V : Type}

def follow (parent : V → V) : Nat → V → V
  | 0, v => v
  | n+1, v => follow parent n (parent v)

theorem reaches [DecidableEq V] {parent root : V → V} {rank : V → Nat}
    (h : Forest parent root rank) (v : V) :
    ∃ n : Nat, parent (follow parent n v) = follow parent n v ∧
      follow parent n v = root v := by
  by_cases eq : parent v = v
  · exact ⟨0, eq, (h.fixes v eq).symm⟩
  obtain ⟨n, a, b⟩ := reaches h (parent v)
  exact ⟨n+1, a, b.trans (h.labelled v)⟩
termination_by rank v
decreasing_by exact h.decreases v eq

-- Updating one link to the grandparent is the primitive in a splitting
-- find. It leaves all observed root labels unchanged, including on other
-- paths that happen to pass through x.
theorem split [DecidableEq V] {p root : V → V} {rank : V → Nat}
    (h : Forest p root rank) (x : V) :
    Forest (fun v => if v = x then p (p x) else p v) root rank := by
  have lower : p (p x) ≠ x → rank (p (p x)) < rank x := by
    intro neq
    by_cases fixed : p x = x
    · exact False.elim (neq (by simp [fixed]))
    by_cases fixed' : p (p x) = p x
    · rw [fixed']
      exact h.decreases x fixed
    exact Nat.lt_trans (h.decreases _ fixed') (h.decreases _ fixed)
  constructor
  · intro v
    by_cases same : v = x <;> simp [same, h.labelled]
  · intro v
    by_cases same : v = x
    · subst v
      simp only [ite_true]
      exact lower
    simp only [ite_eq_right same]
    exact h.decreases v
  · intro v
    by_cases same : v = x
    · subst v
      simp only [ite_true]
      intro eq
      by_cases fixed : p x = x
      · exact h.fixes _ fixed
      have descend := h.decreases x fixed
      have ascend := h.decreases (p x) (by rw [eq]; exact Ne.symm fixed)
      rw [eq] at ascend
      omega
    simp only [ite_eq_right same]
    exact h.fixes v

-- The immutable observation is the root function. K is a normalized
-- relation key (including all input labels, variant or structure type).
-- Constants are inert. Unsupported operations take the full path.
-- G can include the next placeholder and the entire scheduler state.
structure State (V K G : Type) where
  root : V → V
  keys : List K
  external : G

variable {K C G : Type} [DecidableEq K]
variable (key : C → (V → V) → K)
variable (hit : C → State V K G → State V K G)

def step (s : State V K G) (c : C) : State V K G :=
  let k := key c s.root
  if k ∈ s.keys then hit c s else {s with keys := k :: s.keys}

-- Resolve every key through the original root map. The original table
-- and the bounded list of earlier local keys must both miss.
def fresh (root : V → V) (before localKeys : List K) : List C → Prop
  | [] => True
  | c :: rest =>
    let k := key c root
    k ∉ before ∧ k ∉ localKeys ∧ fresh root before (k :: localKeys) rest

theorem unchanged (root : V → V) (before localKeys : List K)
    (external : G) (stmts : List C) (ok : fresh key root before localKeys stmts) :
    let result := stmts.foldl (step key hit) ⟨root, localKeys ++ before, external⟩
    result.root = root ∧ result.external = external := by
  induction stmts generalizing localKeys with
  | nil => exact ⟨rfl, rfl⟩
  | cons c cs ih =>
    obtain ⟨a,b,next⟩ := ok
    simp only [List.foldl_cons, step, List.mem_append, a, b, or_self, ite_false]
    exact ih _ next

-- The last terminal arm has no other predecessor, so its complete state
-- is never merged. Its ready entry is popped immediately, with no other
-- jobs in between. The first transfer and eager merge may mutate G in
-- arbitrary ways before that immediately executed leaf.
theorem terminal {R : Type} (project : (V → V) → R) (first : G → G)
    (s : State V K G) (stmts : List C) (ok : fresh key s.root s.keys [] stmts) :
    let exit := stmts.foldl (step key hit) {s with external := first s.external}
    (project exit.root, exit.external) = (project s.root, first s.external) := by
  obtain ⟨r,g⟩ := unchanged key hit s.root s.keys [] (first s.external) stmts ok
  exact Prod.ext (congrArg project r) g

-- An alias can hit an existing key despite having a different variable.
example : ¬ fresh (fun v r => r v) (fun _ : Nat => 1) [1] [] [2] := by
  simp [fresh]

-- Comparing only with the predecessor misses duplicates within the leaf.
example : ¬ fresh (fun v r => r v) (fun _ : Nat => 1) [] [] [2,3] := by
  simp [fresh]

-- Concrete adverse observations. With output 4 aliased to 1 on a
-- duplicate, deleting either freshness check would change a query.
private def alias (v : Nat) : Nat := if v = 2 then 1 else v
private def keyOf (v : Nat) (r : Nat → Nat) := r v
private def onHit (_ : Nat) (s : State Nat Nat Unit) : State Nat Nat Unit :=
  {s with root := fun v => if v = 4 then 1 else s.root v}

example :
    let s : State Nat Nat Unit := ⟨alias, [1], ()⟩
    (step keyOf onHit s 2).root 4 ≠ s.root 4 := by decide

example :
    let s : State Nat Nat Unit := ⟨alias, [], ()⟩
    ([1,2].foldl (step keyOf onHit) s).root 4 ≠ s.root 4 := by decide

#print axioms reaches
#print axioms split
#print axioms unchanged
#print axioms terminal
end Terminal
