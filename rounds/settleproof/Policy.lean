import Loop

namespace Settle
local notation "R" => (2^128 : Nat)

-- A separate source-level projection contains only natural-number
-- arithmetic and failure order, with no limbs, hints, gas or RC.
inductive Outcome where
  | balance (n : Nat)
  | panic (tag : Nat)
  deriving DecidableEq

def bill : List Line → Nat → Outcome
  | [],b => .balance b
  | x::xs,b =>
    if x.total=0 then .panic divisionByZero else
    let c := x.amount*x.units/x.total
    if c≥R then .panic chargeOverflow else
    let d := c*x.bps/10000
    if d≥R then .panic discountOverflow else
    if c<d then .panic netUnderflow else
    if b<c-d then .panic balanceUnderflow else
    bill xs (b-(c-d))

def observe (r : StepResult) : Option Outcome :=
  match r.exit with
    | .stop a => some (.balance a.balance)
    | .fail _ tag => some (.panic tag)
    | .more _ => none

def view (rows : List Line) (a : Action) : Option Outcome :=
  match a with
    | .stop _ => none
    | .fail _ tag => some (.panic tag)
    | .more s => some (bill rows s.balance)

theorem projectionStep (x : Line) (xs : List Line) (s : State) (gas : 8360≤s.gas) :
    view xs (source (input s (x::xs))).exit = some (bill (x::xs) s.balance) := by
  simp only [source,input,List.length_cons,List.headD_cons,Nat.mul_eq_zero,
    Nat.succ_ne_zero,show (4:Nat) ≠ 0 by decide,or_self,ite_false,Nat.not_lt_of_le gas,
    invoice,applyDiscount,pay]
  rw [bill]
  simp only [ge_iff_le,←Nat.not_lt,ite_not]
  by_cases hd : x.total=0
  · simp [hd,view]
  have charge := Nat.lt_or_ge (x.amount*x.units/x.total) R
  rcases charge with hc|hc
  · by_cases hr : x.amount*x.units/x.total*x.bps/10000<R
    · simp only [hd,ite_false,hc,hr,ite_true]
      by_cases under : x.amount*x.units/x.total<x.amount*x.units/x.total*x.bps/10000
      · simp [under,view]
      by_cases short : s.balance<x.amount*x.units/x.total-x.amount*x.units/x.total*x.bps/10000
      · simp [under,short,view]
      simp only [under,short,ite_false,view]
      simp only [State.balance]
      congr 2 <;> omega
    · simp [hd,hc,hr,view]
  · simp [hd,Nat.not_lt_of_le hc,view]

theorem fuel_step {n g h : Nat} (a : (n+1+1)*8360≤g) (b : g≤h+8360) : (n+1)*8360≤h := by
  rw [Nat.succ_mul] at a
  exact Nat.le_of_add_le_add_right (Nat.le_trans a b)
theorem projection (rows : List Line) (s : State) (safe : s.valid)
    (gas : (rows.length+1)*8360≤s.gas) :
    observe (reference rows s) = some (bill rows s.balance) := by
  induction rows generalizing s with
  | nil =>
    have available : ¬s.gas<8360 := by simp at gas; omega
    simp [reference,source,input,available,bill,observe,State.balance]
  | cons x xs ih =>
    rw [List.length_cons] at gas
    have paid := projectionStep x xs s (by omega)
    have good := progress s x xs safe
    rw [reference]
    cases h : source (input s (x::xs)) with
    | mk a n =>
      rw [h] at paid good
      cases a with
      | more b =>
        have rate : s.gas≤b.gas+8360 := good.2.2.2.2.2.1
        have valid : b.valid := good.2.2.1
        clear good
        have enough := fuel_step gas rate
        have y := ih b valid enough
        simp only [observe,prepend] at y ⊢
        exact y.trans paid
      | fail _ _ => exact paid
      | stop _ => exact False.elim good.2.2

#print axioms projection
end Settle
