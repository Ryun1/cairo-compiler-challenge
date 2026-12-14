import Progress

namespace Settle
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)

-- Only the tail call with a bare ret combines two frames.
def prepend (used : Nat) (z : StepResult) : StepResult :=
  { z with rc := used+z.rc }

def reference : List Line → State → StepResult
  | [],s => source (input s [])
  | x::xs,s =>
    let first := source (input s (x::xs))
    match first.exit with
      | .more a => prepend first.rc (reference xs a)
      | _ => first

def exec (tree : Node) (mode : Bool) : List Line → State → StepResult → Prop
  | [],s,z => tree.run (input s []) mode z 0 0
  | x::xs,s,z =>
    ∃ first, tree.run (input s (x::xs)) mode first 0 0 ∧
      match first.exit with
        | .more a => ∃ rest, exec tree mode xs a rest ∧ z=prepend first.rc rest
        | _ => z=first

def Typed (rows : List Line) : Prop := rows.length*4<K ∧ ∀ x∈rows, x.valid

def Bounds (rows : List Line) (s : State) (r : StepResult) :=
  1≤r.rc ∧ r.rc≤18*rows.length+1 ∧ match r.exit with
    | .more _ => False
    | .fail g _ => g≤s.gas
    | .stop a =>
      a.balance + column rows = s.balance ∧ a.high<R ∧ a.low<R ∧
      a.gas+7120*rows.length≤s.gas+700 ∧ s.gas+700≤a.gas+8360*rows.length ∧
      15*rows.length+1≤r.rc

theorem append (x : Line) (xs : List Line) (a s : State) (used : Nat)
    (r : StepResult) (step : Progress s x ⟨.more a,used⟩) (rest : Bounds xs a r) :
    Bounds (x::xs) s (prepend used r) := by
  rcases r with ⟨action,n⟩
  cases action <;> simp only [Progress,Bounds,prepend,column,List.length_cons,List.map_cons,
    List.sum_cons,and_false] at step rest ⊢ <;> (first | contradiction | omega)

theorem metered (rows : List Line) (s : State) (safe : s.valid) :
    Bounds rows s (reference rows s) := by
  induction rows generalizing s with
  | nil =>
    have lo := safe.2.1
    have hi := safe.2.2
    simp only [reference,source,input,List.length_nil,Nat.zero_mul,ite_true]
    split <;> simp [Bounds,column,State.balance,lo,hi]
  | cons x xs ih =>
    have good := progress s x xs safe
    rw [reference]
    cases h : source (input s (x::xs)) with
    | mk action n =>
      rw [h] at good
      cases action with
      | more a =>
        exact append x xs a s n _ good (ih a good.2.2.1)
      | stop a => exact False.elim good.2.2
      | fail g t => simp only [Progress,Bounds,List.length_cons] at good ⊢; omega

theorem exact_result (rows : List Line) (s : State) (mode : Bool) (z : StepResult)
    (safe : s.valid) (typed : Typed rows) :
    exec spec mode rows s z ↔ z=reference rows s := by
  induction rows generalizing s z with
  | nil =>
    rw [exec,reference]
    exact verified _ _ _ safe (show empty.valid by unfold Line.valid; decide +kernel)
  | cons x xs ih =>
    have valid : x.valid := typed.2 x (by simp)
    have tail : Typed xs := by
      have fit := typed.1
      rw [List.length_cons] at fit
      exact ⟨by omega,fun y mem => typed.2 y (List.mem_cons_of_mem _ mem)⟩
    have good := progress s x xs safe
    rw [exec,reference]
    simp only [verified _ _ _ safe (show (input s (x::xs)).row.valid from valid),
      exists_eq_left]
    cases h : source (input s (x::xs)) with
    | mk action n =>
      rw [h] at good
      cases action with
      | more a =>
        simp only [ih _ _ good.2.2.1 tail,exists_eq_left]
      | stop _ | fail _ _ => rfl

#print axioms exact_result
#print axioms metered
end Settle
