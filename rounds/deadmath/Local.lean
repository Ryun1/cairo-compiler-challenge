-- Append to lateinline/Block.lean. Each permitted core operation is
-- deterministic over its declared inputs and has no implicit output.
namespace Exact
open Late

inductive Operation where
  | add | sub | mul

def runInt (op : Operation) (x y : Int) :=
  match op with
  | .add => x+y
  | .sub => x-y
  | .mul => x*y

-- Preserve the entire continuation (including effects and panics)
-- for a dead destination. "live" lists every observation from it.
theorem dead {α β : Type} (s : State α) (i : Instr α) (live : List Nat)
    (k : List α → β) (unused : i.dst ∉ live) :
    k (live.map (step s i)) = k (live.map s) := by
  congr 1
  apply List.map_congr_left
  intro j hj
  have h : j ≠ i.dst := by rintro rfl; contradiction
  simp [step,write,h]

-- A representative's value is already present in the prefix state.
-- Rewrite all suffix uses of the redundant destination to that
-- representative. Other observations must keep their own variable.
def substVar (fresh available : Nat) (j : Nat) :=
  if j=fresh then available else j

theorem reuse {β : Type} (s : State Int) (op : Operation) (x y first again : Nat)
    (h : s first = runInt op (s x) (s y))
    (tail : List Nat) (observe : List Int → β) :
    let v := runInt op (s x) (s y)
    observe (tail.map (write s again v)) =
      observe ((tail.map (substVar again first)).map s) := by
  dsimp
  rw [List.map_map]
  congr 1
  apply List.map_congr_left
  intro j _
  by_cases e : j = again <;> simp [write,substVar,e,h]

-- An intervening fresh definition cannot invalidate a fact.
theorem carry (s : State Int) (op : Operation) (x y first : Nat)
    (h : s first = runInt op (s x) (s y))
    (code : List (Instr Int))
    (fresh : ∀ i ∈ code, first ≠ i.dst ∧ x ≠ i.dst ∧ y ≠ i.dst) :
    run s code first = runInt op (run s code x) (run s code y) := by
  rw [outside code s first (fun i hi => (fresh i hi).1),
      outside code s x (fun i hi => (fresh i hi).2.1),
      outside code s y (fun i hi => (fresh i hi).2.2)]
  exact h

#print axioms Exact.dead
#print axioms Exact.reuse
#print axioms Exact.carry
end Exact
