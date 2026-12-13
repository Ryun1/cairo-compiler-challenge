-- Additional guard obligations, loaded after Wide.lean.
namespace Wide
open Region

-- CASM jumps on (high - maxHigh) mod PRIME. The splitter specification
-- branches directly on equality only after the first range check.
theorem high_guard (a : Nat) (ha : a < R) :
    (a+(P-H))%P = 0 ↔ a = H := by
  have hp : R+R < P := by decide
  have hh : H < R := by decide
  by_cases h : a < H
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
    omega

-- A failed cap check splits the graph, never saturates the weight.
-- This is a conservative bound even for two maximum legal dependencies.
theorem weight_fits (a b : Nat) (ha : a ≤ 2^122) (hb : b ≤ 2^122) :
    a+b < 2^128 := by omega

-- An early return or panic goes to the same failure continuation.
-- No suffix, including its effects, is evaluated on that path.
def resume {α : Type} (failure : α) (success : Nat → α) : Option Nat → α
  | none => failure
  | some x => success x

theorem field_prefix {α : Type} (failure : α) (success : Nat → α)
    (g : Graph) (ok : Capped g) (v : Nat → Nat) (run : FieldRun g v)
    (out : Option Nat) (compiled : Split (v g.root) out) :
    resume failure success out = resume failure success (checked g g.root) := by
  rw [(sound_complete g ok v run out).mp compiled]

theorem typed_prefix {α : Type} (failure : α) (success : Nat → α)
    (g : Graph) (ok : Closed g) (ts : Nat → Subtotal.Term) (plan : Subtotal.Plan g ts)
    (p : Nat) (root : (ts g.root).pivot = some p)
    (out : Option Nat) (compiled : Subtotal.CheckedAdd p (ts g.root).value out) :
    resume failure success out = resume failure success (checked g g.root) := by
  have valid := (Subtotal.exact_sum g ok ts plan g.root (by omega)).1
  unfold Subtotal.Term.valid at valid
  simp only [root,Option.getD_some] at valid
  have branch := (Subtotal.add_branch p _ valid.2.2.2 (by omega) out).mp compiled
  rw [branch, Subtotal.checked_add g ok ts plan p root]

theorem debit_prefix {α : Type} (failure : α) (success : Nat → α)
    (x : Nat) (xs : List Nat) (hx : x < R) (typed : xs.sum < R)
    (out : Option Nat) (compiled : Subtotal.CheckedSub x
      (xs.foldl (fun a b => (a+b)%P) 0) out) :
    resume failure success out = resume failure success (Subtotal.sequential x xs) := by
  rw [Subtotal.sub_no_wrap xs typed] at compiled
  rw [(Subtotal.sub_branch x _ hx typed out).mp compiled, Subtotal.checked_sub]

-- Conservative local resource model of the field path. A literal
-- may need to be materialized as well as the deferred addition.
theorem cost_default (n : Nat) :
    (3 ≤ n ∧ 2*n + 2 ≤ 3*n ∧ 2*n + 11 ≤ 3*n + 2) ↔ 9 ≤ n := by omega

#print axioms Wide.high_guard
#print axioms Wide.weight_fits
#print axioms Wide.field_prefix
#print axioms Wide.typed_prefix
#print axioms Wide.debit_prefix
#print axioms Wide.cost_default
end Wide
