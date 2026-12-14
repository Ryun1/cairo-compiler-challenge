/- Model an immutable pop including the successful remainder. A failed
   operation returns the original view to its continuation. -/
namespace Guard

def pop {α : Type} (front : Bool) : List α → Option (α × List α)
  | [] => none
  | x::xs =>
    if front then some (x,xs)
    else some ((x::xs).getLast (by simp),(x::xs).dropLast)

def source {α β : Type} (probe action : Bool) (xs : List α)
    (early late : List α → β) (hit : α → List α → β) : β :=
  match pop probe xs with
  | none => early xs
  | some _ =>
    match pop action xs with
    | none => late xs
    | some (x,rest) => hit x rest

def target {α β : Type} (action : Bool) (xs : List α)
    (early : List α → β) (hit : α → List α → β) : β :=
  match pop action xs with
  | none => early xs
  | some (x,rest) => hit x rest

theorem one {α β : Type} (probe action : Bool) (xs : List α)
    (early late : List α → β) (hit : α → List α → β) :
    source probe action xs early late hit = target action xs early hit := by
  cases xs <;> cases probe <;> cases action <;> rfl

def many {α β : Type} (action : Bool) (xs : List α)
    (late : List α → β) (hit : α → List α → β) : List (Bool × (List α → β)) → β
  | [] => target action xs late hit
  | (side,miss)::guards =>
    match pop side xs with
    | none => miss xs
    | some _ => many action xs late hit guards

theorem nonempty {α β : Type} (action : Bool) (x : α) (xs : List α)
    (late : List α → β) (hit : α → List α → β) (checks : List (Bool × (List α → β))) :
    many action (x::xs) late hit checks = target action (x::xs) late hit := by
  induction checks with
  | nil => rfl
  | cons c cs ih =>
    obtain ⟨side,miss⟩ := c
    cases side <;> simpa [many,pop] using ih

theorem chain {α β : Type} (probe action : Bool) (xs : List α)
    (early late : List α → β) (hit : α → List α → β) (checks : List (Bool × (List α → β))) :
    many action xs late hit ((probe,early)::checks) = target action xs early hit := by
  cases xs with
  | nil => rfl
  | cons x xs =>
    cases probe <;> cases action <;> simp [many,pop,nonempty,target]

theorem window {α β : Type} (probe action : Bool) (xs : List α)
    (offset count : Nat) (early late : List α → β) (hit : α → List α → β) :
    source probe action ((xs.drop offset).take count) early late hit =
      target action ((xs.drop offset).take count) early hit := one _ _ _ _ _ _

theorem live : pop true [1,2] ≠ pop false [1,2] := by decide
theorem changed : (pop true [1]).bind (fun x => pop true x.2) ≠ pop true [1] := by decide

def cells (n w : Nat) := (w*n)%Clip.prime
theorem tested (n w : Nat) (wpos : 0 < w) (fit : w*n < Clip.range) :
    (cells n w ≠ 0 ↔ n ≠ 0) := by
  unfold cells
  have lt : w*n < Clip.prime := by unfold Clip.prime Clip.range at *; omega
  rw [Nat.mod_eq_of_lt lt]
  simp [Nat.mul_eq_zero,Nat.ne_of_gt wpos]

theorem addresses (n w j : Nat) (hn : 0 < n) (hj : j < w) :
    j < w*n ∧ w*n-w+j < w*n ∧ w*n-w+j = w*(n-1)+j := by
  have le := Nat.le_mul_of_pos_right w hn
  rw [Nat.mul_sub,Nat.mul_one]
  omega

#print axioms one
#print axioms nonempty
#print axioms chain
#print axioms window
#print axioms live
#print axioms changed
#print axioms tested
#print axioms addresses
end Guard
