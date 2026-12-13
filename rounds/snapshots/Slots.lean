import Std

namespace Slots
-- Abstract one refresh. Old handles are indexed by their ID and fresh
-- allocations by the unique key that requested them in this batch.
abbrev Key := Nat
abbrev Text := List UInt8
abbrev Existing := Key → Option Nat
abbrev Handle := Sum Nat Key
def resolve (old : Existing) (k : Key) : Handle :=
  match old k with
  | some h => .inl h
  | none => .inr k

def distinct (old : Existing) : Prop :=
  ∀ k j h, old k = some h → old j = some h → k = j

theorem no_alias (old : Existing) (ok : distinct old) (k j : Key)
    (same : resolve old k = resolve old j) : k = j := by
  unfold resolve at same
  split at same <;> split at same <;> simp_all [distinct]
  exact ok _ _ _ (by assumption) (by assumption)

def directory (old : Existing) (next : List (Key × Text)) :=
  next.map fun entry => (entry.1, resolve old entry.1)

theorem order (old : Existing) (next : List (Key × Text)) :
    (directory old next).map Prod.fst = next.map Prod.fst := by
  simp [directory, Function.comp_def]

-- Clearing an absent key cannot release any live handle, regardless of
-- order, text equality, or whether another key was freshly allocated.
theorem release (old : Existing) (ok : distinct old) (next : List (Key × Text))
    (k h : Nat) (prior : old k = some h) (gone : k ∉ next.map Prod.fst) :
    Sum.inl h ∉ (directory old next).map Prod.snd := by
  intro present
  obtain ⟨p,hp,eq⟩ := List.mem_map.mp present
  obtain ⟨x,hx,rfl⟩ := List.mem_map.mp hp
  have ident : resolve old x.1 = resolve old k := by simpa [resolve, prior] using eq
  have key := no_alias old ok _ _ ident
  exact gone (List.mem_map.mpr ⟨x,hx,key⟩)

-- Only different text requires a write. After those writes, exact-key
-- lookup and directory order reconstruct the entire incoming snapshot.
def edit (was desired : Text) := if was = desired then was else desired

theorem view (old : Existing) (next : List (Key × Text))
    (before after : Handle → Text)
    (installed : ∀ x ∈ next, after (resolve old x.1) =
        edit (before (resolve old x.1)) x.2) :
    (directory old next).map (fun p => (p.1,after p.2)) = next := by
  unfold directory
  rw [List.map_map]
  conv => rhs; rw [← List.map_id next]
  apply List.map_congr_left
  intro p hp
  simp only [Function.comp_apply, installed p hp, id]
  unfold edit
  split <;> simp_all

#print axioms Slots.no_alias
#print axioms Slots.release
#print axioms Slots.order
#print axioms Slots.view
end Slots
