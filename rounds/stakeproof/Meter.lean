import Sound

namespace Weight
open Checked.DivMod

-- Index the same path by the number of consumed builtin cells.
-- No charge is assigned to a failed symbolic assertion.
inductive Paid (i : Input) (mode : Bool) (z : Answer) : Script → Nat → Nat → Nat → Prop
  | result {v h l} (eq : z=.ok (Term.val i h l v)) : Paid i mode z (.ok v) h l 0
  | panic {tag h l} (eq : z=.panic tag) : Paid i mode z (.panic tag) h l 0
  | zero {v h l n a b} (eq : Term.val i h l v=0) (tail : Paid i mode z a h l n) :
      Paid i mode z (.test v a b) h l n
  | nz {v h l n a b} (ne : Term.val i h l v≠0) (tail : Paid i mode z b h l n) :
      Paid i mode z (.test v a b) h l n
  | left {le : Bool} {v u h l n a b}
      (c : mode=true → ¬(if le then Term.val i h l v ≤ Term.val i h l u
                         else Term.val i h l v < Term.val i h l u))
      (tail : Paid i mode z a h l n) : Paid i mode z (.pick le v u a b) h l n
  | right {le : Bool} {v u h l n a b}
      (c : mode=true → (if le then Term.val i h l v ≤ Term.val i h l u
                        else Term.val i h l v < Term.val i h l u))
      (tail : Paid i mode z b h l n) : Paid i mode z (.pick le v u a b) h l n
  | guess {v q r h l n s} (c : mode=true → q=Term.val i h l v/W ∧ r=Term.val i h l v%W)
      (tail : Paid i mode z s q r n) : Paid i mode z (.guess v s) h l n
  | check {v h l n s} (fit : Term.val i h l v<W) (tail : Paid i mode z s h l n) :
      Paid i mode z (.check v s) h l (n+1)
  | eq {a b h l n s} (agree : Term.val i h l a=Term.val i h l b)
      (tail : Paid i mode z s h l n) : Paid i mode z (.eq a b s) h l n
  | divide {p x d h l n s} (ok : Valid p (Term.val i h l x) (Term.val i h l d))
      (tail : Paid i mode z s h l n) :
      Paid i mode z (.divide p x d s) h l (n+(if p=.small then 3 else 4))

theorem bounded {i mode z s h l n} (paid : Paid i mode z s h l n) :
    Script.run i mode z h l s ∧ n≤s.builtin := by
  induction paid <;> rw [Script.run, Script.builtin]
  case result eq | panic eq => exact ⟨eq,Nat.le_refl _⟩
  case zero h _ ih =>
    rw [ite_eq_left h]
    exact ⟨ih.1,Nat.le_trans ih.2 (Nat.le_max_left _ _)⟩
  case nz h _ ih =>
    rw [ite_eq_right h]
    exact ⟨ih.1,Nat.le_trans ih.2 (Nat.le_max_right _ _)⟩
  case left valid _ ih =>
    exact ⟨.inl ⟨valid,ih.1⟩,Nat.le_trans ih.2 (Nat.le_max_left _ _)⟩
  case right valid _ ih =>
    exact ⟨.inr ⟨valid,ih.1⟩,Nat.le_trans ih.2 (Nat.le_max_right _ _)⟩
  case guess valid _ ih => exact ⟨⟨_,_,valid,ih.1⟩,ih.2⟩
  case check fit _ ih => exact ⟨⟨fit,ih.1⟩,Nat.add_le_add_right ih.2 _⟩
  case eq same _ ih => exact ⟨⟨same,ih.1⟩,ih.2⟩
  case divide valid _ ih =>
    exact ⟨.inl ⟨valid,ih.1⟩,Nat.add_le_add_right ih.2 _⟩

theorem account {i mode z h l s} (ok : ¬Script.uncovered i h l s)
    (run : Script.run i mode z h l s) : ∃ n, Paid i mode z s h l n := by
  induction s generalizing h l <;> rw [Script.uncovered] at ok <;> rw [Script.run] at run
  case reject => contradiction
  case ok => exact ⟨_,.result run⟩
  case panic => exact ⟨_,.panic run⟩
  case test v a b left right =>
    by_cases eq : Term.val i h l v=0
    · rw [ite_eq_left eq] at ok run
      obtain ⟨_,tail⟩ := left ok run
      exact ⟨_,.zero eq tail⟩
    · rw [ite_eq_right eq] at ok run
      obtain ⟨_,tail⟩ := right ok run
      exact ⟨_,.nz eq tail⟩
  case pick _ _ _ a b left right =>
    rcases run with ⟨c,r⟩|⟨c,r⟩
    · obtain ⟨_,tail⟩ := left (fun h => ok (.inl h)) r
      exact ⟨_,.left c tail⟩
    · obtain ⟨_,tail⟩ := right (fun h => ok (.inr h)) r
      exact ⟨_,.right c tail⟩
  case guess v s ih =>
    obtain ⟨q,r,c,body⟩ := run
    obtain ⟨_,tail⟩ := ih (fun h => ok ⟨q,r,h⟩) body
    exact ⟨_,.guess c tail⟩
  case check v s ih =>
    obtain ⟨_,tail⟩ := ih (fun h => ok ⟨run.1,h⟩) run.2
    exact ⟨_,.check run.1 tail⟩
  case eq a b s ih =>
    obtain ⟨_,tail⟩ := ih (fun h => ok ⟨run.1,h⟩) run.2
    exact ⟨_,.eq run.1 tail⟩
  case divide p x d s ih =>
    rcases run with ⟨good,body⟩ | ⟨_,bad⟩
    · obtain ⟨_,tail⟩ := ih (fun h => ok (.inr h)) body
      exact ⟨_,.divide good tail⟩
    · exact (ok (.inl bad)).elim

#print axioms account
#print axioms bounded
end Weight

namespace Weight

-- Reach the maximum by succeeding on a low-denominator branch and
-- failing the second narrowing. These are typed helper operands, with
-- no assertion about the existence of an external staking state.
theorem peak :
    Paid ⟨0,2^128-1,1,1⟩ true (report .unwrap) spec 0 0 18 := by
  unfold spec stage lower failure
  refine .nz (by decide +kernel) ?_
  refine .right (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .divide (by apply small_plan <;> decide +kernel) ?_
  refine .divide (by apply small_plan <;> decide +kernel) ?_
  refine .right (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .nz (by decide +kernel) ?_
  refine .right (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .divide (by apply small_plan <;> decide +kernel) ?_
  refine .divide (by apply small_plan <;> decide +kernel) ?_
  refine .left (by decide +kernel) ?_
  refine .guess (q:=2499999999) (r:=2^128-2500000000) (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .eq (by decide +kernel) ?_
  refine .nz (by decide +kernel) ?_
  refine .check (by decide +kernel) ?_
  refine .nz (by decide +kernel) ?_
  exact .panic rfl

#print axioms peak
end Weight
