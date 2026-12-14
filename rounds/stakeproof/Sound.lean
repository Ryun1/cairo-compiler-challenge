import Math
import Walk

namespace Weight
open Checked Checked.Translation Checked.DivMod Dynamic Dynamic.Stake

-- Strengthen Dynamic.Certified to use the numerical precondition
-- checked on actual live operands by Script.run. This avoids assuming
-- separately that compiler-inferred intervals describe these operands.
def SoundSite (a : Dynamic.Site) : Prop :=
  let p := a.plan
  ∃ c, parseWindow a.words = some c ∧ a.hints = recipe p a.pc a.x a.d ∧
    ∀ m : Mem,
      let x := a.x.read m 0
      let d := a.d.read m 0
      let base := a.ptr.read m 0
      Valid p x d →
      c.accesses m = ordered p base a.index (scratch p m) ∧
      a.nextPtr.read m a.delta = base ∧ a.nextIndex = a.index+p.rcs ∧
      (c.holds m → a.q.read m a.delta=x/d ∧ a.r.read m a.delta=x%d) ∧
      (let f := hint p (x/d)
       let mem := install p m (expected p x d f) f
       c.holds mem ∧ a.ptr.read mem 0=base ∧ a.x.read mem 0=x ∧ a.d.read mem 0=d ∧
       a.q.read mem a.delta=x/d ∧ a.r.read mem a.delta=x%d)

theorem lower_division (a : Dynamic.Site) (ok : a.valid) : SoundSite a := by
  simp only [Dynamic.Site.valid,Bool.and_eq_true,decide_eq_true_eq] at ok
  obtain ⟨_,ptr,vx,vd,_,_,_,out,nextIndex,q,r,delta,hints,parsed⟩ := ok
  refine ⟨_,parsed,hints,?_⟩
  intro m x d base good
  obtain ⟨forced,existsNormal⟩ := summarize _ x d good
  rw [out,delta,q,r]
  refine ⟨checks ..,Ref.stable ..,nextIndex,?_,?_⟩
  · intro h
    rw [Dynamic.interpret] at h
    have data := (forced _ _ h).1
    have qt := congrArg Cells.q data
    have rt := congrArg Cells.r data
    cases k : a.plan <;> rw [k] at qt rt <;> exact ⟨qt,rt⟩
  · obtain ⟨eq,sel,qt,rt⟩ := fresh a.plan m x d
    refine ⟨?_,preserve _ _ _ _ _ ptr,preserve _ _ _ _ _ vx,
            preserve _ _ _ _ _ vd,qt,rt⟩
    rw [Dynamic.interpret,preserve _ _ _ _ _ vx,preserve _ _ _ _ _ vd,sel,eq]
    exact existsNormal

-- Follow all choices admitted by arbitrary hint cells up to a possibly
-- uncovered division. The property is independent of the final result.
def Script.uncovered (i : Input) (h l : Nat) : Script → Prop
  | .reject | .ok _ | .panic _ => False
  | .test v a b => if v.val i h l=0 then a.uncovered i h l else b.uncovered i h l
  | .pick _ _ _ a b => a.uncovered i h l ∨ b.uncovered i h l
  | .guess _ rest => ∃ q r, rest.uncovered i q r
  | .check v rest => v.val i h l<W ∧ rest.uncovered i h l
  | .eq a b rest => a.val i h l=b.val i h l ∧ rest.uncovered i h l
  | .divide p x d rest =>
      ¬Valid p (x.val i h l) (d.val i h l) ∨ rest.uncovered i h l

theorem unconstrained (i : Input) (z : Answer) (h l : Nat) (s : Script)
    (bad : s.uncovered i h l) : s.run i false z h l := by
  induction s generalizing h l <;> rw [Script.uncovered] at bad
  case reject | ok | panic => contradiction
  case test v a b left right =>
    rw [Script.run]
    split at bad
    · rename_i ok
      rw [ite_eq_left ok]
      exact left h l bad
    · rename_i ok
      rw [ite_eq_right ok]
      exact right h l bad
  case pick le a b t u left right =>
    rw [Script.run]
    rcases bad with lft|rgt
    · exact .inl ⟨by simp,left h l lft⟩
    · exact .inr ⟨by simp,right h l rgt⟩
  case guess v rest ih =>
    obtain ⟨q,r,next⟩ := bad
    rw [Script.run]
    exact ⟨q,r,by simp,ih _ _ next⟩
  case check v rest ih | eq _ v rest ih =>
    rw [Script.run]
    exact ⟨bad.1,ih h l bad.2⟩
  case divide p x d rest ih =>
    rw [Script.run]
    by_cases good : Valid p (x.val i h l) (d.val i h l)
    · exact .inl ⟨good,ih h l (bad.resolve_left (fun h => h good))⟩
    · exact .inr ⟨rfl,good⟩

theorem all_covered (i : Input) (ha : i.a<W) (hb : i.b<W) (hd : i.d<W) (he : i.e<W) :
    ¬spec.uncovered i 0 0 := by
  intro bad
  have impossible (z : Answer) := (verified i false z ha hb hd he).mp
      (unconstrained i z _ _ _ bad)
  have conflict : Answer.ok 0 = Answer.ok 1 :=
    (impossible (.ok 0)).trans (impossible (.ok 1)).symm
  contradiction

#print axioms lower_division
#print axioms all_covered
end Weight
