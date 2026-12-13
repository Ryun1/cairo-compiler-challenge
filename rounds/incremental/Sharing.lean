import Std

namespace Reduction

-- A pure leaf returns a value and the number of arithmetic operations it used.
-- Each level of an expanded tree duplicates the entire preceding expression.
-- Only identical operands qualify. The theorem also applies to a repeated
-- multi-leaf subtree by treating that subtree as the leaf.
variable {α : Type}

def tree (leaf : α × Nat) : List (α → α → α) → α × Nat
  | [] => leaf
  | f :: fs =>
    let l := tree leaf fs
    let r := tree leaf fs
    (f l.1 r.1, l.2 + r.2 + 1)

def shared (leaf : α × Nat) : List (α → α → α) → α × Nat
  | [] => leaf
  | f :: fs =>
    let v := shared leaf fs
    (f v.1 v.1, v.2 + 1)

theorem preservation (leaf : α × Nat) (fs : List (α → α → α)) :
    (shared leaf fs).1 = (tree leaf fs).1 := by
  induction fs with
  | nil => rfl
  | cons f fs ih => simp only [tree, shared, ih]

theorem exact_costs (leaf : α × Nat) (fs : List (α → α → α)) :
    (tree leaf fs).2 + 1 = (leaf.2 + 1) * 2^fs.length ∧
    (shared leaf fs).2 = leaf.2 + fs.length := by
  induction fs with
  | nil => simp [tree, shared]
  | cons f fs ih =>
    simp only [tree, shared, List.length_cons, Nat.pow_succ, ← Nat.mul_assoc]
    omega

-- 2,048 copies of a two-operation leaf, with eleven binary levels.
-- These are expression counts. VM instructions include other work.
example (v : α) (fs : List (α → α → α)) (h : fs.length = 11) :
    (tree (v, 2) fs).2 = 6143 ∧ (shared (v, 2) fs).2 = 13 := by
  have costs := exact_costs (v, 2) fs
  rw [h] at costs
  omega

#print axioms preservation
#print axioms exact_costs
end Reduction
