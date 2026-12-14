import Std

namespace Stride

-- The user may return or panic before or after any field. The state
-- can include a complete history of externally visible events. The
-- continuation has no access to the original array through this slot.
inductive Step (σ α : Type) where
  | stop (out : α)
  | more (s : σ)

variable {V σ α : Type}
variable (before : Nat → Nat → σ → Step σ α)
variable (after : Nat → Nat → V → σ → Step σ α)
variable (miss : Nat → Nat → σ → α)
variable (width : Nat)

def successor (row field : Nat) : Nat × Nat :=
  if field + 1 = width then (row + 1, 0) else (row, field + 1)

def position (p : Nat × Nat) := p.1 * width + p.2

theorem progress (row field : Nat) :
    position width (successor width row field) = row * width + field + 1 := by
  unfold successor position
  split <;> simp only [Nat.succ_mul] <;> omega

theorem in_record (row field : Nat) (h : field < width) :
    (successor width row field).2 < width := by
  unfold successor
  split <;> simp <;> omega

-- The row base is obtainable either by a checked constant increment or
-- by checked multiplication of the range item. A rejected arithmetic
-- operation stops at its original position in 'before' or 'after'.
theorem step (row : Nat) : row * width + width = (row + 1) * width := by
  rw [Nat.succ_mul]

def run (cursor : Bool) (fuel : Nat) (xs : List V) (p : Nat × Nat) (s : σ) : σ ⊕ α :=
  match fuel with
  | 0 => .inl s
  | n + 1 =>
    match before p.1 p.2 s with
    | .stop out => .inr out
    | .more t =>
      match (if cursor then xs.head? else xs[position width p]?) with
      | none => .inr (miss p.1 p.2 t)
      | some x =>
        match after p.1 p.2 x t with
        | .stop out => .inr out
        | .more u => run cursor n (if cursor then xs.drop 1 else xs)
                       (successor width p.1 p.2) u

theorem prefix_equal (fuel : Nat) (xs : List V) (p : Nat × Nat) (s : σ) :
    run before after miss width false fuel xs p s =
      run before after miss width true fuel (xs.drop (position width p)) p s := by
  induction fuel generalizing p s with
  | zero => rfl
  | succ fuel ih =>
    rw [run, run]
    simp only [Bool.false_eq_true, ite_false, ite_true, List.head?_drop]
    cases before p.1 p.2 s with
    | stop => rfl
    | more t =>
      cases xs[position width p]? with
      | none => rfl
      | some x =>
        simp only
        cases after p.1 p.2 x t with
        | stop => rfl
        | more u =>
          simp only [List.drop_drop]
          have h := ih (successor width p.1 p.2) u
          rw [progress] at h
          exact h

theorem entry (fuel : Nat) (xs : List V) (s : σ) :
    run before after miss width false fuel xs (0,0) s =
    run before after miss width true fuel xs (0,0) s := by
  simpa [position] using prefix_equal before after miss width fuel xs (0,0) s

-- Element size and record width are independent. The post-pop pointer
-- is the address needed by the next projection or next loop iteration.
theorem pointer (row field start cells length : Nat)
    (positive : cells > 0) (valid : row * width + field ≤ length) :
    let i := row * width + field
    (start + i * cells ≠ start + length * cells ↔ i < length) ∧
    start + i * cells + cells =
      start + position width (successor width row field) * cells := by
  dsimp
  constructor
  · constructor
    · intro h
      by_cases e : row * width + field = length
      · rw [e] at h
        contradiction
      omega
    · intro h
      have := Nat.mul_lt_mul_of_pos_right h positive
      omega
  · rw [progress, Nat.succ_mul, Nat.add_assoc]

-- The matching failure cases cannot justify relaxed use order or count.
example : position 3 (1,0) ≠ 2 := by decide +kernel
example : position 2 (0,1) ≠ 0 := by decide +kernel
example : ([3,5,7] : List Nat)[2]? ≠ (([3,5,7] : List Nat).drop 1).head? := by decide +kernel

#print axioms progress
#print axioms in_record
#print axioms step
#print axioms prefix_equal
#print axioms entry
#print axioms pointer
end Stride
