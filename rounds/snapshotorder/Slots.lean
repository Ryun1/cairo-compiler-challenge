-- Load after recompile/Index.lean.
namespace Managed

-- index k is present exactly for a key appearing in the next ordered
-- snapshot. The position is unique because the map has unique keys.
def present (index : Nat → Option Nat) (next : Store) : Prop :=
  ∀ k, index k = none ↔ next k = none

theorem surviving (disk : Nat → Bool) (base live next : Store)
    (ok : Covers disk base live) (index : Nat → Option Nat)
    (keys : present index next)
    (closed : ∀ k h, live k = some h → index k = none → base k = none)
    (slot : Nat → Option Nat)
    (place : ∀ k i, index k = some i → slot i = live k)
    (selectSlot : ∀ k i h, index k = some i → slot i = some h → next k = some h)
    (order : ∀ k, disk k = false → (next k = none ↔ base k = none)) :
    Covers disk base next := by
  refine retain disk base live next ok ?_ ?_ order
  · intro k h hb missing
    have bad := closed k h (ok.same k h hb) ((keys k).mpr missing)
    simp [hb] at bad
  · intro k h hl survives
    cases e : index k with
    | none => exact False.elim (survives ((keys k).mp e))
    | some i => exact selectSlot k i h e ((place k i e).trans hl)

theorem no_collision (index : Nat → Option Nat)
    (unique : ∀ x y i, index x = some i → index y = some i → x = y)
    (x y i : Nat) (a : index x = some i) (distinct : x ≠ y) :
    index y ≠ some i := fun b => distinct (unique x y i a b)

#print axioms Managed.surviving
#print axioms Managed.no_collision
end Managed
