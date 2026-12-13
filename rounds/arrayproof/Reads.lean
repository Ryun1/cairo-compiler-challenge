/- Model the optimizer's exact length transfer and backwards use test.
   The payload is already forwarded by another optimization. We need
   the chosen arm, even when no value or residual cursor survives. -/
namespace Reads

inductive Op
  | get (i : Nat)
  | front
  | back
  | consume

def read (xs : List α) : Op → Option α × List α
  | .get i => (xs[i]?, xs)
  | .front | .consume => (xs.head?, xs.tail)
  | .back => (xs.getLast?, xs.dropLast)

def predict (n : Nat) : Op → Bool × Nat
  | .get i => (decide (i < n), n)
  | .front | .back | .consume => (decide (0 < n), n - 1)

theorem push {xs : List α} {n : Nat} (h : xs.length = n) (x : α) :
    (xs ++ [x]).length = n + 1 := by simp [h]

theorem checked_push {n : Nat} (fits : n < 2^32 - 1) :
    (n + 1) % 2^32 = n + 1 := Nat.mod_eq_of_lt (by omega)

theorem retains_old {xs : List α} (x : α) (i : Nat) (h : i < xs.length) :
    (xs ++ [x])[i]? = xs[i]? := by
  exact List.getElem?_append_left h

theorem hit (xs : List α) (op : Op) :
    (read xs op).1.isSome = (predict xs.length op).1 := by
  cases op with
  | get i =>
    by_cases h : i < xs.length
    · simp [read, predict, h]
    · simp [read, predict, h]
  | front | consume => cases xs <;> simp [read, predict]
  | back =>
    cases xs with
    | nil => simp [read, predict]
    | cons a as =>
      have hs : (a :: as).getLast? = some ((a :: as).getLast (by simp)) := by
        simp [List.getLast?_eq_some_getLast]
      simp [read, predict, hs]

theorem residual (xs : List α) (op : Op) :
    (read xs op).2.length = (predict xs.length op).2 := by
  cases op <;> simp [read, predict, List.length_dropLast]

def steps (xs : List α) : List Op → List Bool × List α
  | [] => ([], xs)
  | op :: ops =>
    let item := read xs op
    let rest := steps item.2 ops
    (item.1.isSome :: rest.1, rest.2)

def model (n : Nat) : List Op → List Bool × Nat
  | [] => ([], n)
  | op :: ops =>
    let item := predict n op
    let rest := model item.2 ops
    (item.1 :: rest.1, rest.2)

theorem trace (xs : List α) (ops : List Op) :
    (steps xs ops).1 = (model xs.length ops).1 ∧
    (steps xs ops).2.length = (model xs.length ops).2 := by
  induction ops generalizing xs with
  | nil => simp [steps, model]
  | cons op tail ih =>
    have h := ih (read xs op).2
    rw [residual] at h
    simp [steps, model, hit, h.1, h.2]

/- A result slot counts as erased only when its one consuming operation
   already disappeared. Every occurrence, including repetitions of a
   variable, occupies its own slot. -/
def count : List Bool → Nat
  | [] => 0
  | true :: rest => count rest + 1
  | false :: rest => count rest

theorem count_le (slots : List Bool) : count slots ≤ slots.length := by
  induction slots with
  | nil => simp [count]
  | cons b rest ih => cases b <;> simp [count] <;> omega

theorem closed (slots : List Bool) :
    count slots = slots.length ↔ ∀ b ∈ slots, b = true := by
  induction slots with
  | nil => simp [count]
  | cons b rest ih =>
    cases b
    · have := count_le rest
      simp [count]
      omega
    · simp [count, ih]

/- Model a continuation with arbitrary observable effects. It may depend
   on all read outcomes. After the use check it cannot inspect either
   the dead elements or the residual cursor. -/
theorem erase (xs : List α) (ops : List Op) (k : List Bool → β) :
    k (steps xs ops).1 = k (model xs.length ops).1 :=
  congrArg k (trace xs ops).1

theorem one_use_blocks (slots : List Bool) (live : false ∈ slots) :
    count slots ≠ slots.length := by
  intro h
  have impossible := (closed slots).mp h false live
  contradiction

#print axioms push
#print axioms checked_push
#print axioms retains_old
#print axioms hit
#print axioms residual
#print axioms trace
#print axioms count_le
#print axioms closed
#print axioms erase
#print axioms one_use_blocks
end Reads
