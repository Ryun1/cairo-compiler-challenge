import Std

namespace Rebuild

variable {S T Id Key Block : Type}

-- Visit variables in statement input/output or match-input/arm order.
-- The functions can change state after every individual variable.
def walk (step : S → Id → Id × S) (s : S) : List Id → List Id × S
  | [] => ([], s)
  | x :: xs =>
    let (y, s₁) := step s x
    let (ys, s₂) := walk step s₁ xs
    (y :: ys, s₂)

def pair (resolve : S → Id → Id × S) (number : T → Id → Id × T)
    (s : S × T) (x : Id) : Id × (S × T) :=
  let (y, a) := resolve s.1 x
  let (z, b) := number s.2 y
  (z, a, b)

theorem commute (resolve : S → Id → Id × S) (number : T → Id → Id × T)
    (s : S) (t : T) (xs : List Id) :
    walk (pair resolve number) (s, t) xs =
      (let (ys, a) := walk resolve s xs
       let (zs, b) := walk number t ys
       (zs, a, b)) := by
  induction xs generalizing s t with
  | nil => rfl
  | cons x xs ih =>
    simp only [walk, pair, ih]

-- A goto may filter, collapse or reorder its key-value pairs after
-- representative lookup. Keep its complete transformation opaque.
inductive Part (Id : Type) where
  | localIds (ids : List Id)
  | edge (remapping : List (Id × Id))

variable (resolve : S → Id → Id × S) (number : T → Id → Id × T)
         (edge : S × T → List (Id × Id) → List Id × (S × T))

def old (s : S × T) : Part Id → List Id × (S × T)
  | .localIds xs =>
    let (ys, a) := walk resolve s.1 xs
    let (zs, b) := walk number s.2 ys
    (zs, a, b)
  | .edge rs => edge s rs

def owned (s : S × T) : Part Id → List Id × (S × T)
  | .localIds xs => walk (pair resolve number) s xs
  | .edge rs => edge s rs

-- Arbitrary interleavings of local statement streams and goto operations.
-- The result keeps each ordered stream and the final state of both maps.
def chain (step : S → Part Id → List Id × S) (s : S) :
    List (Part Id) → List (List Id) × S
  | [] => ([], s)
  | h :: tail =>
    let (xs, a) := step s h
    let (rest, b) := chain step a tail
    (xs :: rest, b)

theorem ordered (s : S × T) (parts : List (Part Id)) :
    chain (owned resolve number edge) s parts = chain (old resolve number edge) s parts := by
  have same : owned resolve number edge = old resolve number edge := by
    funext st p
    cases p with
    | localIds xs => exact commute resolve number st.1 st.2 xs
    | edge => rfl
  rw [same]

-- The traversal has already selected mutually disjoint merged chains.
-- Read and replace each consumed block by an empty value. Put no
-- restriction on the source data or on block order.
variable [DecidableEq Key]

def move (empty : Block) (table : Key → Block) : List Key → List Block
  | [] => []
  | k :: rest =>
    table k :: move empty (fun y => if y = k then empty else table y) rest

theorem read_once (empty : Block) (table : Key → Block) (order : List Key)
    (unique : order.Nodup) : move empty table order = order.map table := by
  induction order generalizing table with
  | nil => rfl
  | cons h t ih =>
    rw [List.nodup_cons] at unique
    rw [move, List.map_cons, ih _ unique.2]
    congr 1
    apply List.map_congr_left
    intro y hy
    have ne : y ≠ h := by
      intro eq
      exact unique.1 (eq ▸ hy)
    simp [ne]

-- Duplicated heads retain the original borrow-and-clone path.
theorem ownership (empty : Block) (table : Key → Block) (order : List Key)
    (canMove : Bool) (safe : canMove → order.Nodup) :
    (if canMove then move empty table order else order.map table) = order.map table := by
  split
  · exact read_once empty table order (safe ‹_›)
  · rfl

#print axioms commute
#print axioms ordered
#print axioms read_once
#print axioms ownership

end Rebuild
