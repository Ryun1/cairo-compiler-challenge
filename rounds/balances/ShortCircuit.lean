-- A finite region may execute only total, unobservable operations.
-- Its branches end at the deferred tag test or at one closed continuation.
namespace ShortCircuit
inductive Region (α : Type) where
  | test (onSuccess : α)
  | closed
  | step (next : Region α)
  | branch (choice : Bool) (left right : Region α)

def run {α} (failed : Bool) (exit : α) : Region α → α
  | .test result => if failed then exit else result
  | .closed => exit
  | .step next => run failed exit next
  | .branch choice left right =>
    if choice then run failed exit left else run failed exit right

-- The continuation result can be the entire trace including payload,
-- storage/environment and return value. If effects inside the region are
-- observable or if the exit depends on skipped variables this does not apply.
theorem bypass {α} (region : Region α) (exit : α) (failed : Bool) :
    run failed exit region = if failed then exit else run false exit region := by
  cases failed
  · rfl
  · induction region with
    | test result => rfl
    | closed => rfl
    | step next ih => exact ih
    | branch choice left right l r =>
      cases choice <;> simp_all [run]

abbrev W : Nat := 2^128
def value (lo hi : Nat) : Nat := lo + W*hi

-- Full-width conditions for the two distinct overflow paths.
theorem credit (a h b k : Nat) (ha : a < W) (hb : b < W) :
    W*W ≤ value a h + value b k ↔
      W ≤ h+k ∨ (h+k = W-1 ∧ W ≤ a+b) := by
  unfold value
  unfold W at *
  omega

theorem debit (a h b k : Nat) (ha : a < W) (hb : b < W) :
    value a h < value b k ↔ h < k ∨ (h=k ∧ a < b) := by
  unfold value
  unfold W at *
  omega

-- Counterexamples if one admits an additional effect or distinct errors.
example : ([1,2], false) ≠ ([1], false) := by decide +kernel
example : run true 7 (.closed : Region Nat) ≠ 11 := by decide +kernel
#print axioms bypass
#print axioms credit
#print axioms debit
end ShortCircuit
