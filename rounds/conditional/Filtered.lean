namespace Checked.Reduction

-- The decoder has three outcomes per record. A malformed record stops
-- immediately, even when a later contribution would have overflowed.
inductive Item
  | includeAmount (x : Nat)
  | skip
  | invalid (errorCode : Nat)
  deriving DecidableEq

inductive Exit
  | done (subtotal : Nat)
  | malformed (errorCode index : Nat)
  | overflow (index : Nat)
  deriving DecidableEq

def valid (elem : Nat) : Item → Prop
  | .includeAmount x => x < elem
  | _ => True

def checked (t i a : Nat) : List Item → Exit
  | [] => .done a
  | .skip::xs => checked t (i+1) a xs
  | .invalid code::_ => .malformed code i
  | .includeAmount x::xs =>
    if a+x < t then checked t (i+1) (a+x) xs else .overflow i

def deferred (t i a : Nat) : List Item → Exit
  | [] => if a < t then .done a else .overflow i
  | .skip::xs => deferred t (i+1) a xs
  | .invalid code::_ => .malformed code i
  | .includeAmount x::xs => deferred t (i+1) ((a+x)%P) xs

theorem filtered (t elem i a : Nat) (xs : List Item)
    (ht : t ≤ W) (hx : ∀ x ∈ xs, valid elem x)
    (room : estimate a xs.length elem < t) :
    deferred t i a xs = checked t i a xs := by
  induction xs generalizing i a with
  | nil =>
    simp [estimate] at room
    simp [deferred,checked,room]
  | cons x xs ih =>
    simp only [List.forall_mem_cons] at hx
    unfold estimate at room
    rw [List.length_cons, Nat.add_mul, Nat.one_mul] at room
    cases x with
    | skip =>
      exact ih (i+1) a hx.2 (by unfold estimate; omega)
    | invalid => rfl
    | includeAmount x =>
      have amount : x < elem := hx.1
      have ok : a+x < t := by omega
      have bounded : a+x < P := Nat.lt_trans (Nat.lt_of_lt_of_le ok ht) (by decide)
      rw [deferred, Nat.mod_eq_of_lt bounded, checked, ite_eq_left ok]
      exact ih (i+1) (a+x) hx.2 (by unfold estimate; omega)

-- Use the raw span length as a conservative upper bound. At least one
-- input cell must be consumed per valid record and per invalid attempt.
theorem guardedFilter (s e n t elem a f g : Nat) (xs : List Item)
    (hs : s<P) (he : e<P) (pop : Complete e s n)
    (progress : xs.length ≤ n)
    (ht : width t) (widen : elem<t) (ha : a<t)
    (hx : ∀ x ∈ xs, valid elem x)
    (ok : Gates t elem a (distance s e) f g) :
    (if f != 0 && g != 0 then deferred t 0 a xs else checked t 0 a xs) =
      checked t 0 a xs := by
  have canonical : distance s e < P := Nat.mod_lt _ (by decide)
  have gate := gates_exact _ _ _ _ _ _ ht widen ha canonical ok
  have len := (length_iff _ _ _ hs he).mp pop
  split
  · rename_i active
    simp at active
    have room := (gate.mp active).2
    rw [← len] at room
    exact filtered t elem 0 a xs (width_le _ ht) hx
      (Nat.lt_of_le_of_lt (Nat.add_le_add_left (Nat.mul_le_mul_right _ progress) a) room)
  · rfl

-- Distinct mixed-error outcomes. Even the index of the failure is observable.
example : checked 256 0 255 [.skip,.includeAmount 1,.invalid 17] = .overflow 1 := by decide
example : checked 256 0 255 [.skip,.invalid 17,.includeAmount 1] = .malformed 17 1 := by decide

#print axioms filtered
#print axioms guardedFilter
end Checked.Reduction

namespace Checked.Reduction

-- A symbolic view of the observed five-word stack transfer. No
-- unchecked or stale cell may stand for the new subtotal.
inductive Datum
  | rc | gas | cursor | stop | amount | total | updated
  deriving DecidableEq
open Datum

abbrev Cell := Option (Datum × Nat)
inductive Transfer
  | copy (back offset : Nat)
  | add (a b : Nat)
  | jump (target : Nat)

def rewind (s : List Cell) : List Transfer → Option (Nat × List Cell)
  | [.jump pc] => some (pc, (s.take 5).reverse)
  | .copy (i+1) n :: rest => do
    let (symbol,k) ← (s[i]?).join
    rewind (some (symbol,k+n)::s) rest
  | .add (i+1) (j+1) :: rest => do
    guard ((s[i]?).join == some (total,0))
    guard ((s[j]?).join == some (amount,0))
    rewind (some (updated,0)::s) rest
  | _ => none

def stack (cold paid : Bool) : List Cell :=
  (if cold && paid then [some (updated,0),none] else []) ++
  [none,none,some (stop,0),some (cursor,2),none,none,some (amount,0)]
  ++ List.replicate 7 none ++ [some (gas,0),none,some (total,0)]
  ++ List.replicate 3 none ++ [some (rc,0)]

def expected (cold paid : Bool) : Nat × List Cell :=
  (if cold then 281 else 79, [(rc,if cold && paid then 6 else 5),
    (gas,if cold && !paid then 370 else 0),(cursor,3),(stop,0),
    (if paid then updated else total,0)].map some)
end Checked.Reduction
