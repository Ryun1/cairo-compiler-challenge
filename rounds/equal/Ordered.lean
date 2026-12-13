-- Keep an arbitrary state throughout, e.g. the exact ordered comparison trace.
-- A stop (unequal or panic) carries its own final state and payload.
namespace Ordered

variable {α σ : Type}

inductive Status (σ : Type) where
  | next (state : σ)
  | stop (state : σ) (panic : Option Nat)

def bind (result : Status σ) (k : σ → Status σ) : Status σ :=
  match result with
  | .next s => k s
  | .stop s p => .stop s p

variable (cmp : α → α → σ → Status σ)

def scalar : List (α × α) → σ → Status σ
  | [], s => .next s
  | (x,y) :: tail, s => bind (cmp x y s) (scalar tail)

theorem append (xs ys : List (α × α)) (s : σ) :
    scalar cmp (xs ++ ys) s = bind (scalar cmp xs s) (scalar cmp ys) := by
  induction xs generalizing s with
  | nil => rfl
  | cons p rest ih =>
    rcases p with ⟨x,y⟩
    simp only [List.cons_append, scalar]
    cases cmp x y s with
    | next t => exact ih t
    | stop => rfl

theorem divide (xs ys : List α) (h : xs.length = ys.length) :
    xs.zip ys = (xs.take 8).zip (ys.take 8) ++ (xs.drop 8).zip (ys.drop 8) := by
  rw [← List.zip_append (by simp only [List.length_take, h]), List.take_append_drop,
      List.take_append_drop]

def blocks (xs ys : List α) (s : σ) : Status σ :=
  if _ : 8 ≤ xs.length then
    if 8 ≤ ys.length then
      bind (scalar cmp ((xs.take 8).zip (ys.take 8)) s)
        (blocks (xs.drop 8) (ys.drop 8))
    else .stop s none
  else scalar cmp (xs.zip ys) s
termination_by xs.length
decreasing_by simp only [List.length_drop]; omega

theorem blocks_eq (xs ys : List α) (s : σ) (h : xs.length = ys.length) :
    blocks cmp xs ys s = scalar cmp (xs.zip ys) s := by
  rw [blocks]
  split
  · rw [ite_eq_left (by omega), divide xs ys h, append]
    congr 1
    funext t
    exact blocks_eq (xs.drop 8) (ys.drop 8) t (by simp only [List.length_drop, h])
  · rfl
termination_by xs.length
decreasing_by simp only [List.length_drop]; omega

def spanEq (xs ys : List α) (s : σ) : Status σ :=
  if xs.length != ys.length then .stop s none
  else scalar cmp (xs.zip ys) s

def optimized (xs ys : List α) (s : σ) : Status σ :=
  if xs.length != ys.length then .stop s none
  else match xs, ys with
    | [], _ => .next s
    | _, [] => .stop s none
    | x :: left, y :: right => bind (cmp x y s) (blocks cmp left right)

theorem ordered (xs ys : List α) (s : σ) :
    optimized cmp xs ys s = spanEq cmp xs ys s := by
  unfold optimized spanEq
  split
  · rfl
  · rename_i lengths
    simp at lengths
    cases xs <;> cases ys <;> simp at lengths
    · rfl
    · rename_i x left y right
      change bind _ _ = bind _ _
      congr 1
      funext t
      exact blocks_eq cmp left right t lengths

def twoPairs (xs ys : List α) (s : σ) : Status σ :=
  if xs.length != ys.length then .stop s none
  else match xs, ys with
    | [], _ => .next s
    | _, [] => .stop s none
    | x :: left, y :: right => bind (cmp x y s) fun t =>
      match left, right with
      | [], _ => .next t
      | _, [] => .stop t none
      | a :: l, b :: r => bind (cmp a b t) (blocks cmp l r)

theorem ordered_two (xs ys : List α) (s : σ) :
    twoPairs cmp xs ys s = spanEq cmp xs ys s := by
  unfold twoPairs spanEq
  split
  · rfl
  · rename_i lengths
    simp at lengths
    cases xs <;> cases ys <;> simp at lengths
    · rfl
    · rename_i x left y right
      change bind _ _ = bind _ _
      congr 1
      funext t
      cases left <;> cases right <;> simp at lengths
      · rfl
      · rename_i a l b r
        change bind _ _ = bind _ _
        congr 1
        funext u
        exact blocks_eq cmp l r u lengths

-- Valid one-cell, bounded spans with non-wrapping offsets. An adversary can
-- choose either multi-pop branch, but the selected field difference must fit
-- the range-check cell. Both sides must agree for equal-length spans.
abbrev P : Nat := 2^251 + 17*2^192 + 1
abbrev H : Nat := 2^128

theorem pop8 (n : Nat) (h : n < 2^64) :
    ((n + P - 8) % P < H ↔ 8 ≤ n) ∧ ((P + 7 - n) % P < H ↔ n < 8) := by
  unfold H P
  omega

theorem comparison (x y : Nat) (hx : x < 2^64) (hy : y < 2^64) :
    (x + P - y) % P = 0 ↔ x = y := by
  unfold P
  omega

theorem withdraw (g cost : Nat) (hg : g < H) (hc : cost < H) :
    ((g + P - cost) % P < H ↔ cost ≤ g) ∧
    ((g + H - cost) % P < H ↔ g < cost) := by
  unfold H P at *
  omega

#print axioms ordered
#print axioms ordered_two
#print axioms pop8
#print axioms comparison
#print axioms withdraw
end Ordered
