import Std

namespace DiscardUnit

abbrev Store (V : Type) := Nat → Option V

def update {V : Type} (s : Store V) (key : Nat) (v : V) : Store V :=
  fun k => if k=key then some v else s k

-- Any observable outcome is allowed at the chosen arm. In particular
-- it can depend on the incoming state, append a log, or represent a panic.
def Ignores {V State Result : Type}
    (arm : Store V → State → Result) (payload binder : Nat) : Prop :=
  ∀ a b σ, (∀ i, i ≠ payload → i ≠ binder → a i = b i) → arm a σ = arm b σ

-- Prefix ends in an observable result or supplies state and SSA values.
-- Only the known core unit is constructed between prefix and arm.
def run {V State Result : Type}
    (before : Result ⊕ (Store V × State))
    (value invert : Bool) (arms : Bool → Store V → State → Result)
    (assign : Store V → Store V) : Result :=
  match before with
  | .inl r => r
  | .inr (s,σ) => arms (if invert then !value else value) (assign s) σ

theorem drop {V State Result : Type} (unit : V) (payload binder : Nat)
    (before : Result ⊕ (Store V × State)) (value invert : Bool)
    (arms : Bool → Store V → State → Result)
    (dead : Ignores (arms (if invert then !value else value)) payload binder) :
    run before value invert arms
      (fun s => update (update s payload unit) binder unit) =
    run before value invert arms id := by
  cases before with
  | inl => rfl
  | inr pair =>
    rcases pair with ⟨s,σ⟩
    apply dead
    intro i p b
    simp [update,p,b]

-- A live observation of either binding invalidates the rule.
example : run (.inr ((fun _ => none), ())) true false
    (fun _ (s : Store Unit) _ => s 1) (fun s => update (update s 0 ()) 1 ()) ≠
    run (.inr ((fun _ => none), ())) true false
    (fun _ (s : Store Unit) _ => s 1) id := by decide

#print axioms drop
end DiscardUnit
