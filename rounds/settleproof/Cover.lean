import Sound
import Loop
import Machine

namespace Settle
local notation "R" => (2^128 : Nat)

-- Follow all choices admitted by arbitrary hint cells up to a possibly
-- uncovered division. The property is independent of the final result.
def Node.uncovered (i : Input) (h l : Nat) : Node → Prop
  | .reject | .emit _ _ _ _ _ | .error _ _ _ => False
  | .test v a b => if v.val i h l=0 then a.uncovered i h l else b.uncovered i h l
  | .pick _ _ _ a b => a.uncovered i h l ∨ b.uncovered i h l
  | .guess _ rest => ∃ q r, rest.uncovered i q r
  | .check v rest => v.val i h l<R ∧ rest.uncovered i h l
  | .eq a b rest => a.val i h l=b.val i h l ∧ rest.uncovered i h l
  | .divide p x d rest =>
      ¬Weight.Valid p (x.val i h l) (d.val i h l) ∨ rest.uncovered i h l
  | .fixed x d rest =>
      ¬x.val i h l/d<R ∨ rest.uncovered i h l

theorem unconstrained (i : Input) (z : StepResult) (h l : Nat) (s : Node)
    (bad : s.uncovered i h l) : s.run i false z h l := by
  induction s generalizing h l <;> rw [Node.uncovered] at bad
  case reject | emit | error => contradiction
  case test v a b left right =>
    rw [Node.run]
    split at bad
    · rename_i ok
      rw [ite_eq_left ok]
      exact left h l bad
    · rename_i ok
      rw [ite_eq_right ok]
      exact right h l bad
  case pick le a b t u left right =>
    rw [Node.run]
    rcases bad with lft|rgt
    · exact .inl ⟨by simp,left h l lft⟩
    · exact .inr ⟨by simp,right h l rgt⟩
  case guess v rest ih =>
    obtain ⟨q,r,next⟩ := bad
    rw [Node.run]
    exact ⟨q,r,by simp,ih _ _ next⟩
  case check v rest ih | eq _ v rest ih =>
    rw [Node.run]
    exact ⟨bad.1,ih h l bad.2⟩
  case divide p x d rest ih =>
    rw [Node.run]
    by_cases good : Weight.Valid p (x.val i h l) (d.val i h l)
    · exact .inl ⟨good,ih h l (bad.resolve_left (fun h => h good))⟩
    · exact .inr ⟨rfl,good⟩

  case fixed x d rest ih =>
    rw [Node.run]
    by_cases good : x.val i h l/d<R
    · exact .inl ⟨good,ih h l (bad.resolve_left (fun h => h good))⟩
    · exact .inr ⟨rfl,good⟩

theorem all_covered (i : Input) (safe : i.account.valid) (typed : i.row.valid) :
    ¬spec.uncovered i 0 0 := by
  intro bad
  have impossible (z : StepResult) := (verified i false z safe typed).mp
      (unconstrained i z _ _ _ bad)
  have conflict : StepResult.mk (.fail 0 0) 0 = StepResult.mk (.fail 0 0) 1 :=
    (impossible _).trans (impossible _).symm
  contradiction

#print axioms all_covered
end Settle
