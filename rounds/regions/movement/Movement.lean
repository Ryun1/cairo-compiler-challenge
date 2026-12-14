import Std

namespace Movement

variable {α β : Type}

abbrev Edit (α : Type) := Nat × Option α
abbrev State (α : Type) := List α × List α

-- The stable descending sort is shared by both implementations. A tie
-- retains the caller's order, regardless of which operation comes first.
def descending : Nat → List (Edit α) → Prop
  | _, [] => True
  | n, (i, _) :: rest => i ≤ n ∧ descending i rest

def change (op : Option α) (xs : List α) : List α :=
  match op with
  | some x => x :: xs
  | none => xs.tail

def splice (xs : List α) (e : Edit α) : List α :=
  xs.take e.1 ++ change e.2 (xs.drop e.1)

theorem insert (xs : List α) (i : Nat) (a : α) (h : i ≤ xs.length) :
    xs.insertIdx i a = splice xs (i, some a) := by
  unfold splice
  simp only [change]
  induction xs generalizing i with
  | nil => simp at h; subst i; rfl
  | cons hd tl ih =>
    cases i with
    | zero => rfl
    | succ i =>
      change hd :: (tl.insertIdx i a) = hd :: (tl.take i ++ a :: tl.drop i)
      rw [ih i (by simpa using h)]

theorem erase (xs : List α) (i : Nat) :
    xs.eraseIdx i = splice xs (i, none) := by
  simp only [List.eraseIdx_eq_take_drop_succ, splice, change, List.tail_drop]

def stackOp (op : Option α) (s : List α) : List α :=
  match op with
  | some x => s ++ [x]
  | none => s.dropLast

def moveTail (st : State α) (i : Nat) := st.2 ++ (st.1.drop i).reverse

def step (st : State α) (e : Edit α) : State α :=
  (st.1.take e.1, stackOp e.2 (moveTail st e.1))

def finish (st : State α) := st.1 ++ st.2.reverse

-- A legal removal in the vector never pops an empty suffix.
theorem safe (st : State α) (i : Nat) (h : i < (finish st).length) :
    (moveTail st i).length > 0 := by
  simp only [moveTail, finish, List.length_append, List.length_reverse, List.length_drop] at *
  omega

theorem reversed (op : Option α) (s : List α) :
    (stackOp op s).reverse = change op s.reverse := by
  cases op with
  | some a => simp [stackOp, change]
  | none =>
    have h := List.dropLast_reverse (l := s.reverse)
    simp only [List.reverse_reverse] at h
    change s.dropLast.reverse = s.reverse.tail
    rw [h, List.reverse_reverse]

theorem one (st : State α) (e : Edit α) (h : e.1 ≤ st.1.length) :
    finish (step st e) = splice (finish st) e := by
  simp only [step, finish, splice, moveTail, reversed, List.reverse_append,
             List.reverse_reverse, List.take_append_of_le_length h, List.drop_append_of_le_length h]

theorem all (st : State α) (es : List (Edit α)) (h : descending st.1.length es) :
    finish (es.foldl step st) = es.foldl splice (finish st) := by
  induction es generalizing st with
  | nil => rfl
  | cons e es ih =>
    have hi : e.1 ≤ st.1.length ∧ descending e.1 es := h
    rw [List.foldl_cons, List.foldl_cons, ih, one st e hi.1]
    simp only [step, List.length_take, Nat.min_eq_left hi.1]
    exact hi.2

def run (xs : List α) (es : List (Edit α)) := finish (es.foldl step (xs, []))

theorem batch (xs : List α) (es : List (Edit α)) (h : descending xs.length es) :
    run xs es = es.foldl splice xs := by
  rw [run, all _ _ h]
  simp [finish]

-- Original locations stand for values, including payloads from other blocks.
-- Neither distinct values nor uniqueness of sources is needed.
def payload (f : α → β) (e : Edit α) : Edit β := (e.1, e.2.map f)

theorem by_label (f : α → β) (xs : List α) (es : List (Edit α)) :
    (es.map (payload f)).foldl splice (xs.map f) = (es.foldl splice xs).map f := by
  induction es generalizing xs with
  | nil => rfl
  | cons e es ih =>
    have mapped : splice (xs.map f) (payload f e) = (splice xs e).map f := by
      rcases e with ⟨i, _ | x⟩ <;> simp [splice, payload, change]
    rw [List.map_cons, List.foldl_cons, List.foldl_cons, mapped, ih]

theorem identity (f : α → β) (xs : List α) (es : List (Edit α))
    (h : descending xs.length es) (noChange : run xs es = xs) :
    (es.map (payload f)).foldl splice (xs.map f) = xs.map f := by
  rw [by_label, ←batch xs es h, noChange]

#print axioms insert
#print axioms erase
#print axioms safe
#print axioms all
#print axioms batch
#print axioms by_label
#print axioms identity
end Movement
