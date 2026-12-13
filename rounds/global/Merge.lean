-- Appended to ../proof/Arithmetic.lean.
namespace Checked.Merge

-- A key identifies a predecessor. The row at that predecessor supplies a
-- canonical unsigned literal or an existing typed SSA source. The payload
-- includes the ordered effects accumulated by that predecessor.
structure Edge where
  pred : Nat
  bounds : Bounds
  value : Nat
  effects : List Nat

def fits (a b : Bounds) : Prop := b.lo ≤ a.lo ∧ a.hi ≤ b.hi

def hull (a b : Bounds) : Bounds := ⟨min a.lo b.lo, max a.hi b.hi⟩

def merge : List Edge → Option Bounds
  | [] => none
  | e :: es => some (match merge es with
      | none => e.bounds
      | some b => hull e.bounds b)

theorem covers (es : List Edge) (b : Bounds) (ok : merge es = some b)
    (e : Edge) (member : e ∈ es) : fits e.bounds b := by
  induction es generalizing b with
  | nil => simp [merge] at ok
  | cons head tail ih =>
    cases ht : merge tail with
    | none =>
      cases tail with
      | nil =>
        simp [merge] at ok
        simp at member
        subst b e
        exact ⟨Nat.le_refl _,Nat.le_refl _⟩
      | cons => simp [merge] at ht
    | some t =>
      simp only [merge,ht,Option.some.injEq] at ok
      subst b
      rcases List.mem_cons.mp member with rfl | mem
      · exact ⟨Nat.min_le_left _ _,Nat.le_max_left _ _⟩
      · obtain ⟨lower,upper⟩ := ih t ht mem
        exact ⟨Nat.le_trans (Nat.min_le_right _ _) lower,
               Nat.le_trans upper (Nat.le_max_right _ _)⟩

theorem least (es : List Edge) (b w : Bounds) (ok : merge es = some b)
    (all : ∀ e ∈ es, fits e.bounds w) : fits b w := by
  induction es generalizing b with
  | nil => simp [merge] at ok
  | cons head tail ih =>
    have hh := all head (by simp)
    cases ht : merge tail with
    | none =>
      simp only [merge,ht,Option.some.injEq] at ok
      subst b
      exact hh
    | some t =>
      have h := ih t ht (fun e he => all e (List.mem_cons_of_mem head he))
      simp only [merge,ht,Option.some.injEq] at ok
      subst b
      unfold fits at *
      simp only [hull]
      omega

-- The certificate binds the list to the whole incoming edge index. It must
-- reconstruct the same runtime value at both the narrowed and original uses.
def valid (preds : List Nat) (rows : List Edge) (dst : Nat) (b wide : Bounds) : Prop :=
    rows.map Edge.pred = preds ∧ preds.Nodup ∧
    (∀ e ∈ rows, e.pred < dst ∧ inRange e.value e.bounds) ∧
    merge rows = some b ∧ fits b wide

def cast (b : Bounds) (v : Nat) : Option Nat :=
  if b.lo ≤ v ∧ v ≤ b.hi then some v else none

def transport (b wide : Bounds) (e : Edge) : Option (Nat × Nat × List Nat) := do
  let narrow ← cast b e.value
  let restored ← cast wide narrow
  return (narrow, restored, e.effects)

theorem transport_all (preds : List Nat) (rows : List Edge) (dst : Nat) (b wide : Bounds)
    (ok : valid preds rows dst b wide) (index p : Nat) (atPred : preds[index]? = some p) :
    ∃ e, rows[index]? = some e ∧ e.pred = p ∧ e.pred < dst ∧
      transport b wide e = some (e.value,e.value,e.effects) := by
  obtain ⟨keys,_,facts,exactHull,inclusion⟩ := ok
  rw [← keys, List.getElem?_map] at atPred
  cases h : rows[index]? with
  | none => simp [h] at atPred
  | some e =>
    simp only [h,Option.map_some,Option.some.injEq] at atPred
    have mem := List.mem_of_getElem? h
    obtain ⟨lt,he⟩ := facts e mem
    have inc := covers rows b exactHull e mem
    unfold fits at inc inclusion
    unfold inRange at he
    have c1 : cast b e.value = some e.value := ite_eq_left (by omega)
    have c2 : cast wide e.value = some e.value := ite_eq_left (by omega)
    exact ⟨e,rfl,atPred,lt,by simp [transport,c1,c2]⟩

#print axioms covers
#print axioms least
#print axioms transport_all
end Checked.Merge
