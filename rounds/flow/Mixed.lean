import Std

namespace Mixed

-- Every leaf of a selection is either typed with a suitable bound or
-- a literal. A rejecting leaf blocks the entire plan.
inductive Tree where
  | input (width : Nat) (value : Fin width)
  | literal (value : Nat)
  | join (branch : Bool) (yes no : Tree)

def eval : Tree → Nat
  | .input _ n => n.val
  | .literal n => n
  | .join b x y => if b then eval x else eval y

def plan (bound : Nat) : Tree → Option (Fin bound)
  | .input w v => if h : w ≤ bound then some ⟨v, Nat.lt_of_lt_of_le v.isLt h⟩ else none
  | .literal n => if h : n < bound then some ⟨n, h⟩ else none
  | .join b x y => do
    let a ← plan bound x
    let c ← plan bound y
    return if b then a else c

theorem inclusion (bound : Nat) (t : Tree) (result : Fin bound)
    (h : plan bound t = some result) :
    eval t = result.val := by
  induction t generalizing result with
  | input w v | literal v =>
    rw [plan] at h
    split at h
    · cases h
      rfl
    · contradiction
  | join b x y hx hy =>
    cases ax : plan bound x <;> cases ay : plan bound y <;>
      simp [plan, ax, ay] at h
    cases b <;> simp_all [eval]

example : plan 65536 (.join true (.literal 0) (.literal 65536)) = none := by decide

theorem unsigned_wide (x y : Nat) : x * y = y * x := Nat.mul_comm _ _
theorem signed_wide (x y : Int) : x * y = y * x := Int.mul_comm _ _

-- This is reuse of the same total operation at identical inputs. There is no
-- assumption that division is commutative or that denominator checks can move.
theorem ordered_reuse {α β γ δ : Type} (op : α → β → γ)
    (a : α) (b : β) (k : γ → γ → δ) :
    k (op a b) (op a b) = (let result := op a b; k result result) := rfl

#print axioms inclusion
#print axioms unsigned_wide
#print axioms signed_wide
#print axioms ordered_reuse
end Mixed
