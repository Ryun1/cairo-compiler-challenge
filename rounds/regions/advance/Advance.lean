import Std

namespace Advance

-- The continuation can inspect the original index and the current item
-- from each cursor. Missing elements, user effects, early exhaustion
-- and panics may produce any observable result or state.
inductive Step (σ α : Type) where
  | stop (result : α)
  | recur (state : σ)

inductive Outcome (σ α : Type) where
  | ok (result : α)
  | increment (state : σ)
  | fuel (state : σ)

variable {A B σ α : Type}
variable (body : Nat → Option A → Option B → σ → Step σ α)
variable (last : Nat)

def indexed : Nat → List A → List B → Nat → σ → Outcome σ α
  | 0, _, _, _, s => .fuel s
  | n+1, xs, ys, i, s =>
    match body i xs[i]? ys[i]? s with
    | .stop result => .ok result
    | .recur t =>
      if i < last then indexed n xs ys (i+1) t else .increment t

def advanced : Nat → List A → List B → Nat → σ → Outcome σ α
  | 0, _, _, _, s => .fuel s
  | n+1, xs, ys, i, s =>
    match body i xs.head? ys.head? s with
    | .stop result => .ok result
    | .recur t =>
      if i < last then advanced n (xs.drop 1) (ys.drop 1) (i+1) t else .increment t

-- Keep the same continuation arguments and resulting trace at every
-- finite prefix, including a failing increment. Widths, aliasing,
-- unequal lengths and the chosen stopping point are unconstrained.
theorem suffixes (fuel : Nat) (xs : List A) (ys : List B) (i : Nat) (s : σ) :
    indexed body last fuel xs ys i s =
      advanced body last fuel (xs.drop i) (ys.drop i) i s := by
  induction fuel generalizing i s with
  | zero => rfl
  | succ n ih =>
    rw [indexed,advanced,List.head?_drop,List.head?_drop]
    cases body i xs[i]? ys[i]? s with
    | stop => rfl
    | recur t =>
      simp only [List.drop_drop]
      by_cases h : i < last
      · simp only [h,ite_true]
        exact ih _ _
      · simp [h]

theorem closed (fuel : Nat) (xs : List A) (ys : List B) (s : σ) :
    indexed body last fuel xs ys 0 s = advanced body last fuel xs ys 0 s := by
  simpa using suffixes body last fuel xs ys 0 s

-- The specialized first iteration consumes a head before calling the
-- unspecialized generated function. Original index one must see tail.
theorem first (fuel : Nat) (x : A) (xs : List A) (y : B) (ys : List B) (s : σ) :
    indexed body last fuel (x::xs) (y::ys) 1 s = advanced body last fuel xs ys 1 s := by
  exact suffixes body last fuel (x::xs) (y::ys) 1 s

-- Variable-size array elements. At an in-range index the original
-- box and the new head have the same address. If exhausted there is
-- no head and no speculative read.
theorem address (base stride length i : Nat) (positive : stride > 0)
    (valid : i ≤ length) :
    (base+i*stride ≠ base+length*stride ↔ i < length) ∧
    (base+i*stride)+stride = base+(i+1)*stride := by
  constructor
  · constructor
    · intro h
      by_cases done : i = length
      · subst i
        contradiction
      omega
    · intro h
      have lt := Nat.mul_lt_mul_of_pos_right h positive
      omega
  rw [Nat.succ_mul,Nat.add_assoc]

-- The cursor proof does not apply to a nonzero entry or a skipped
-- increment. A second observation of the original span is also distinct.
example : ([4,9] : List Nat).head? ≠ ([4,9] : List Nat)[1]? := by decide +kernel
example : ([4,9] : List Nat)[0]? ≠ (([4,9] : List Nat).drop 1).head? := by decide +kernel
example : ([4,9] : List Nat).length ≠ (([4,9] : List Nat).drop 1).length := by decide +kernel

#print axioms Advance.closed
#print axioms Advance.first
#print axioms Advance.address
end Advance
