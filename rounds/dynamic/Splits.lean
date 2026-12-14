/- The slice model is imported by textual concatenation in review.py,
   so its 12 checked foundations remain the exact preceding pin. -/
namespace Splits

def segment (xs : List α) (start n : Nat) :=
  if start + n ≤ xs.length then some ((xs.drop start).take n) else none

def difference (m n : Nat) := if n ≤ m then some (m - n) else none

theorem successful {xs : List α} {start n : Nat} (ok : start + n ≤ xs.length) :
    difference xs.length n = some (xs.length - n) ∧
    segment xs n (xs.length - n) = some (xs.drop n) := by
  have h : n ≤ xs.length := by omega
  have t : (xs.drop n).take (xs.length - n) = xs.drop n := by
    apply List.take_of_length_le
    simp
  simp [difference, h, segment, t]

theorem equivalent (xs : List α) (n : Nat) :
    segment xs 0 n = none ↔ difference xs.length n = none := by
  simp [segment, difference]

theorem zero (xs : List α) (n : Nat) (ok : n ≤ xs.length) :
    xs.drop n = [] ↔ xs.length = n := by
  simp
  omega

theorem defined_size (xs : List α) (n : Nat) (ok : n ≤ xs.length) :
    (xs.take n).length = n := by simp [Nat.min_eq_left ok]

theorem nonzero_failure (xs : List α) :
    segment xs 1 xs.length = none ∧ difference xs.length xs.length = some 0 := by
  simp [segment, difference]

inductive Outcome (α : Type) where
  | bad
  | short
  | extra
  | payload (xs : List α)

def checked (xs : List α) (n : Nat) : Outcome α :=
  if n < 2^32 then
    if n ≤ xs.length then
      if xs.drop n = [] then .payload (xs.take n) else .extra
    else .short
  else .bad

def project (xs : List α) (n : Nat) : Outcome α :=
  if n < 2^32 then
    if n ≤ xs.length then
      if xs.length = n then .payload (xs.take n) else .extra
    else .short
  else .bad

theorem distinct (xs : List α) (n : Nat) :
    checked xs n = project xs n := by
  unfold checked project
  by_cases ok : n ≤ xs.length
  · simp only [zero xs n ok]
  · simp [ok]

def observe (fail : β) (pass : List α → β) : Outcome α → β
  | .payload xs => pass xs
  | _ => fail

theorem complete (xs : List α) (n : Nat) (valid : xs.length < 2^32)
    (fail : β) (pass : List α → β) :
    observe fail pass (checked xs n) = if xs.length = n then pass xs else fail := by
  rw [distinct]
  unfold project
  by_cases eq : xs.length = n
  · subst n
    simp [valid, observe]
  · by_cases small : n < 2^32 <;> by_cases fit : n ≤ xs.length <;>
      simp [small, fit, eq, observe]

theorem canonical (x y : Nat) (_hx : x < Slices.field) (hy : y < Slices.field) :
    Slices.delta x y = 0 ↔ x = y := by
  unfold Slices.delta
  split <;> omega

theorem field_exact (xs : List α) (n : Nat) (valid : xs.length < 2^32)
    (canon : n < Slices.field) (fail : β) (pass : List α → β) :
    observe fail pass (checked xs n) =
      if Slices.delta n xs.length = 0 then pass xs else fail := by
  have bound : xs.length < Slices.field := by unfold Slices.field; omega
  rw [complete xs n valid]
  simp only [canonical n xs.length canon bound, eq_comm (a := n)]

#print axioms successful
#print axioms equivalent
#print axioms zero
#print axioms defined_size
#print axioms nonzero_failure
#print axioms distinct
#print axioms complete
#print axioms canonical
#print axioms field_exact

end Splits
