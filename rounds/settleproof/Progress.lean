import Charge

namespace Settle
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)

def Line.net (x : Line) : Nat :=
  let c := x.amount*x.units/x.total
  c - c*x.bps/10000

def column (rows : List Line) : Nat := (rows.map Line.net).sum

-- The step relation includes the first failing row. A return through
-- the recursive call consumes the rest of the span in that callee.
def Progress (s : State) (x : Line) (r : StepResult) :=
  1≤r.rc ∧ r.rc≤18 ∧ match r.exit with
    | .stop _ => False
    | .fail g _ => g≤s.gas
    | .more a => a.valid ∧ a.balance+x.net=s.balance ∧
        a.gas+7120≤s.gas ∧ s.gas≤a.gas+8360 ∧ 15≤r.rc

theorem enough (s : State) (x : Line) (safe : s.valid)
    (fits : x.net≤s.balance) (g rc : Nat) (upper : g+7120≤s.gas)
    (lower : s.gas≤g+8360) (min : 15≤rc) (max : rc≤18) :
    Progress s x ⟨.more ⟨g,(s.balance-x.net)%R,(s.balance-x.net)/R⟩,rc⟩ := by
  obtain ⟨gas,lo,hi⟩ := safe
  have small : s.balance<R*R := by unfold State.balance; omega
  unfold State.balance at fits small
  unfold Progress State.valid State.balance
  dsimp only
  omega

theorem progress (s : State) (x : Line) (rest : List Line) (safe : s.valid) :
    Progress s x (source (input s (x::rest))) := by
  simp only [source,input,List.length_cons,List.headD_cons, Nat.mul_eq_zero,
    Nat.succ_ne_zero,show (4:Nat) ≠ 0 by decide,or_self,ite_false]
  by_cases out : s.gas<8360
  · rw [ite_eq_left out]; simp [Progress]
  rw [ite_eq_right out]
  unfold invoice applyDiscount pay
  dsimp only
  repeat' split
  all_goals
    first
    | refine enough s x safe ?_ _ _ ?_ ?_ ?_ ?_ <;> (try simp only [Line.net]) <;> omega
    | simp only [Progress] <;> (try omega)

end Settle
