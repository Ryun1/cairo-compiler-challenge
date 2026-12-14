import Std

namespace Siblings

-- Key stands for a syntax kind and the structural sequence of key-field IDs.
-- A spare slot abbreviates an untouched suffix of inline entries, followed
-- by a map that has never been used. Slots are filled once, never evicted.
inductive Counts (Key : Type) where
  | spare (remaining : Nat)
  | slot (key : Key) (count : Nat) (rest : Counts Key)
  | overflow (table : Key → Nat)

namespace Counts
variable {Key : Type} [DecidableEq Key]

def empty : Nat → Counts Key
  | 0 => .overflow (fun _ => 0)
  | n+1 => .spare n

def capacity : Counts Key → Nat
  | .spare n => n+1
  | .slot _ _ next => next.capacity + 1
  | .overflow _ => 0

def get (k : Key) : Counts Key → Nat
  | .spare _ => 0
  | .slot x v next => if k = x then v else next.get k
  | .overflow f => f k

-- Return the old count and increment just this key. The map is modeled
-- extensionally, assuming exact structural equality on every collision.
def take (k : Key) : Counts Key → Nat × Counts Key
  | .spare n => (0, .slot k 1 (empty n))
  | .slot x v next =>
    if k = x then (v, .slot x (v+1) next)
    else
      let (n, tail) := next.take k
      (n, .slot x v tail)
  | .overflow f => (f k, .overflow (fun y => if y = k then f k + 1 else f y))

@[simp] theorem empty_get (n : Nat) (k : Key) : (empty n).get k = 0 := by
  cases n <;> rfl

omit [DecidableEq Key] in
@[simp] theorem empty_capacity (n : Nat) : (empty (Key := Key) n).capacity = n := by
  cases n <;> rfl

theorem previous (s : Counts Key) (k : Key) : (s.take k).1 = s.get k := by
  induction s with
  | spare | overflow => rfl
  | slot x n next ih => by_cases hk : k = x <;> simp [take, get, hk, ih]

theorem update (s : Counts Key) (k y : Key) :
    (s.take k).2.get y = s.get y + if y = k then 1 else 0 := by
  induction s with
  | spare => by_cases h : y = k <;> simp [take, get, h]
  | overflow => by_cases h : y = k <;> simp [take, get, h]
  | slot x n next ih =>
    by_cases hk : k = x
    · subst k
      by_cases hy : y = x <;> simp [take, get, hy]
    · by_cases hy : y = x
      · subst y
        simp [take, get, hk, Ne.symm hk]
      · simp [take, get, hk, hy, ih]

def process (s : Counts Key) (xs : List Key) : Counts Key :=
  xs.foldl (fun v k => (v.take k).2) s

theorem after_prefix (s : Counts Key) (xs : List Key) (k : Key) :
    (s.process xs).get k = s.get k + xs.count k := by
  induction xs generalizing s with
  | nil => simp [process]
  | cons x xs ih =>
    change (((s.take x).2).process xs).get k = _
    rw [ih, update]
    by_cases h : x = k
    · subst x
      simp [Nat.add_assoc, Nat.add_comm]
    · simp [h, Ne.symm h]

-- For every parent, every prefix and every next child, including repeated
-- keys on either side of the inline capacity boundary.
theorem chronological (n : Nat) (xs : List Key) (k : Key) :
    (((empty n).process xs).take k).1 = xs.count k := by
  rw [previous, after_prefix, empty_get, Nat.zero_add]

def probes (k : Key) : Counts Key → Nat
  | .spare _ => 1
  | .slot x _ next => if k = x then 1 else next.probes k + 1
  | .overflow _ => 0

theorem retained (s : Counts Key) (k : Key) : (s.take k).2.capacity = s.capacity := by
  induction s with
  | spare => simp [take, capacity]
  | overflow => rfl
  | slot x n next ih => by_cases h : k = x <;> simp [take, capacity, ih, h]

theorem fixed (s : Counts Key) (xs : List Key) : (s.process xs).capacity = s.capacity := by
  induction xs generalizing s with
  | nil => rfl
  | cons x xs ih =>
    change (((s.take x).2).process xs).capacity = _
    rw [ih, retained]

-- Count just inline slots. At most one overflow lookup follows them.
theorem bounded (n : Nat) (xs : List Key) (k : Key) :
    ((empty n).process xs).probes k ≤ n := by
  have bound (s : Counts Key) : s.probes k ≤ s.capacity := by
    induction s with
    | spare => simp [probes, capacity]
    | overflow => simp [probes, capacity]
    | slot x v next ih =>
      by_cases h : k = x <;> simp [probes, capacity, h, ih]
  simpa only [fixed, empty_capacity] using bound ((empty n).process xs)

#print axioms previous
#print axioms update
#print axioms after_prefix
#print axioms chronological
#print axioms bounded
end Counts
end Siblings
