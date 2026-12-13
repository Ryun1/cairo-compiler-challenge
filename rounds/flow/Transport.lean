import Std

namespace Transport

inductive Results where
  | single (id : Nat)
  | other (ids : List Nat)
deriving DecidableEq

def pack : List Nat → Results
  | [x] => .single x
  | xs => .other xs

def unpack : Results → List Nat
  | .single x => [x]
  | .other xs => xs

theorem contents (xs : List Nat) : unpack (pack xs) = xs := by
  cases xs with
  | nil => rfl
  | cons x tail => cases tail <;> rfl

theorem injective (xs ys : List Nat) : pack xs = pack ys ↔ xs = ys := by
  constructor
  · intro h
    simpa [contents] using congrArg unpack h
  · intro h
    rw [h]

-- Intersection keeps only identical entries, including the output order.
def agree {α : Type} [DecidableEq α] (l r : Option α) : Option α :=
  if l = r then l else none

theorem join (x y : Option (List Nat)) :
    agree (x.map pack) (y.map pack) = (agree x y).map pack := by
  cases x <;> cases y <;> simp [agree, injective] <;> split <;> rfl

-- Materialize n-1 independent copies and transfer the original to the last arm.
def fork {α : Type} (table : α) : Nat → List α
  | 0 => []
  | n+1 => List.replicate n table ++ [table]

theorem same_tables {α : Type} (t : α) (n : Nat) :
    fork t n = List.replicate n t := by
  cases n with
  | zero => rfl
  | succ n =>
    unfold fork
    rw [List.replicate_succ']

theorem no_renames (uses : List Nat) :
    uses.map (fun id => (none : Option Nat).getD id) = uses := by
  exact List.map_id uses

#print axioms contents
#print axioms join
#print axioms same_tables
#print axioms no_renames
end Transport
