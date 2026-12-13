import Std

namespace Conserved

-- Record the first failure and how many successful iterations preceded
-- it. Keep the final credit as an observed output on successful return.
inductive Result where
  | ok (remaining paid : Nat)
  | debit (index : Nat)
  | credit (index : Nat)
  deriving DecidableEq

def original (limit : Nat) : List Nat → Nat → Nat → Nat → Result
  | [], remaining, paid, _ => .ok remaining paid
  | x::xs, remaining, paid, i =>
      if x ≤ remaining then
        if paid+x ≤ limit then original limit xs (remaining-x) (paid+x) (i+1)
        else .credit i
      else .debit i

def fused (opening : Nat) : List Nat → Nat → Nat → Result
  | [], remaining, i =>
      if remaining ≤ opening then .ok remaining (opening-remaining) else .debit i
  | x::xs, remaining, i =>
      if x ≤ remaining then fused opening xs (remaining-x) (i+1)
      else .debit i

-- No length bound or distributional assumption on the input. An
-- accepted debit proves its own credit safe, even for u256::MAX.
theorem cons (limit opening remaining paid amount : Nat)
    (valid : opening ≤ limit) (invariant : remaining+paid=opening)
    (accepted : amount ≤ remaining) :
    paid+amount ≤ limit ∧ (remaining-amount)+(paid+amount)=opening := by
  omega

theorem simulate (limit opening : Nat) (valid : opening ≤ limit)
    (xs : List Nat) (remaining paid i : Nat)
    (invariant : remaining+paid=opening) :
    original limit xs remaining paid i = fused opening xs remaining i := by
  induction xs generalizing remaining paid i with
  | nil =>
    rw [original,fused,ite_eq_left (by omega)]
    congr 1
    omega
  | cons x xs ih =>
    rw [original,fused]
    by_cases h : x ≤ remaining
    · obtain ⟨safe,inv⟩ := cons _ _ _ _ _ valid invariant h
      rw [ite_eq_left h, ite_eq_left safe, ite_eq_left h]
      exact ih _ _ _ inv
    · simp [h]

theorem closed (limit opening : Nat) (valid : opening ≤ limit) (xs : List Nat) :
    original limit xs opening 0 0 = fused opening xs opening 0 :=
  simulate _ _ valid _ _ _ _ (by omega)

theorem first_failure (opening : Nat) (valid : opening < 2^256)
    (xs : List Nat) (i : Nat) :
    original (2^256-1) xs opening 0 0 = .debit i ↔
      fused opening xs opening 0 = .debit i := by
  rw [closed _ _ (by omega)]

-- The caller can resume arbitrary work only after obtaining exactly
-- the same pair or the same failure. No intermediate totals escape.
theorem continuation {α : Type} (resume : Result → α)
    (opening : Nat) (valid : opening < 2^256) (xs : List Nat) :
    resume (original (2^256-1) xs opening 0 0) = resume (fused opening xs opening 0) := by
  rw [closed _ _ (by omega)]

-- Reject credit-first order. The first debit and credit may both be
-- invalid at the same step, making the source order observable.
def reversed (limit : Nat) : List Nat → Nat → Nat → Nat → Result
  | [], remaining, paid, _ => .ok remaining paid
  | x::xs, remaining, paid, i =>
    if paid+x ≤ limit then
      if x ≤ remaining then reversed limit xs (remaining-x) (paid+x) (i+1)
      else .debit i
    else .credit i

example : reversed (2^256-1) [2^256-1,1] (2^256-1) 0 0 = .credit 1 ∧
    fused (2^256-1) [2^256-1,1] (2^256-1) 0 = .debit 1 := by decide +kernel

example : original 10 [1] 1 10 0 = .credit 0 ∧ fused 1 [1] 1 0 = .ok 0 1 := by
  decide +kernel

#print axioms Conserved.closed
#print axioms Conserved.first_failure
#print axioms Conserved.continuation
end Conserved
