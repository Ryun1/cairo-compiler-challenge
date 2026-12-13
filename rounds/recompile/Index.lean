import Std

namespace Managed

abbrev Store := Nat → Option Nat

-- Bindings point to handles, not to cached copies of their text.
structure Covers (disk : Nat → Bool) (base live : Store) : Prop where
  same : ∀ k h, base k = some h → live k = some h
  complete : ∀ k, disk k = false → base k = live k

def lookup (disk : Nat → Bool) (base live : Store) (k : Nat) : Option Nat :=
  if (base k).isSome || !disk k then base k else live k

theorem select (disk : Nat → Bool) (base live : Store)
    (ok : Covers disk base live) (k : Nat) : lookup disk base live k = live k := by
  cases h : base k with
  | none =>
    cases hd : disk k
    · rw [← ok.complete k hd]
      simp [lookup,hd]
    · simp [lookup,hd,h]
  | some i => simp [lookup,h,ok.same k i h]

-- Any read observes the same answer for every possible subsequent text
-- write and every disk, virtual or external fallback.
theorem reads (disk : Nat → Bool) (base live : Store)
    (ok : Covers disk base live) (k : Nat) (read : Nat → α) (fallback : Nat → α) :
    ((lookup disk base live k).map read).getD (fallback k) =
      ((live k).map read).getD (fallback k) := by rw [select disk base live ok]

theorem retain (disk : Nat → Bool) (base live next : Store)
    (ok : Covers disk base live)
    (remains : ∀ k h, base k = some h → next k ≠ none)
    (reuse : ∀ k h, live k = some h → next k ≠ none → next k = some h)
    (others : ∀ k, disk k = false → (next k = none ↔ base k = none)) :
    Covers disk base next := by
  have fixed : ∀ k h, base k = some h → next k = some h :=
    fun k h e => reuse k h (ok.same k h e) (remains k h e)
  refine ⟨fixed, ?_⟩
  intro k hk
  cases h : base k with
  | none => exact ((others k hk).mpr h).symm
  | some i => exact (fixed k i h).symm

theorem reset (disk : Nat → Bool) (next : Store) : Covers disk next next :=
  ⟨fun _ _ h => h, fun _ _ => rfl⟩

#print axioms Managed.select
#print axioms Managed.reads
#print axioms Managed.retain
#print axioms Managed.reset
end Managed
