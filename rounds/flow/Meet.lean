import Std

namespace Meet

-- The partition key contains the representatives from both incoming edges.
abbrev Key := Nat × Nat

def unique (seen : List Nat) : List Nat → List Nat
  | [] => []
  | x :: xs => if x ∈ seen then unique seen xs else x :: unique (x :: seen) xs

theorem members (xs seen : List Nat) (x : Nat) :
    x ∈ unique seen xs ↔ x ∈ xs ∧ x ∉ seen := by
  induction xs generalizing seen with
  | nil => simp [unique]
  | cons y ys ih =>
    rw [unique]
    split <;> simp only [List.mem_cons, ih] <;> grind

def group (key : Nat → Key) (k : Key) (xs : List Nat) :=
  xs.filter (fun x => key x == k)

def leader (key : Nat → Key) (k : Key) (xs : List Nat) (v : Nat) : Prop :=
  v ∈ group key k xs ∧ ∀ x ∈ group key k xs, v ≤ x

theorem same_leader (key : Nat → Key) (k : Key) (xs : List Nat) (v : Nat) :
    leader key k (unique [] xs) v ↔ leader key k xs v := by
  simp [leader, group, members]

theorem canonical (key : Nat → Key) (k : Key) (xs : List Nat) (a b : Nat)
    (ha : leader key k xs a) (hb : leader key k (unique [] xs) b) :
    a = b := by
  have h := (same_leader key k xs b).mp hb
  exact Nat.le_antisymm (ha.2 b h.1) (h.2 a ha.1)

theorem partition (key : Nat → Key) (x y : Nat) :
    key x = key y ↔ (key x).1 = (key y).1 ∧ (key x).2 = (key y).2 :=
  Prod.ext_iff

#print axioms canonical
#print axioms partition
end Meet
