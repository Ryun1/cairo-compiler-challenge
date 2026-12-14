import Leading

namespace Ledger
open Checked.Reduction

def wrapped (ops : List Op) (s : Sum) : Words :=
  let terms := ops.flatMap (Op.words 3)
  let rc : Int := -6
  let update := instr 18470 0 rc 1
  let check := instr 16386 (-1) rc 0
  [instr 18474 1 (-5) (-4),instr 2566 (-1) (-1) 1,7,
   instr 18468 (-1) 0 1,W,check,jump,40+(terms.length:Int),check] ++ terms ++
  splitWords rc 1 15 ++
  [bump,14,update,2,lit,0,lit,0,copy (-19),ret,update,4,jump,6,bump,8,
   update,1,call,8,copy (-9),lit,1,copy (-4),copy (-4),ret,
   lit,message (.credit s),call,3,ret,bump,1,instr 16385 (-3) (-1) 0,
   copy (-1),instr 18468 0 (-2) 1,1,ret]

def wrappedHints (ops : List Op) : List Hint :=
  let n := 9+(ops.flatMap (Op.words 3)).length
  [.less 1 0 W (-1),.less n (-1) W 0,.limbs (n+2) (-2) W 3 4,.allocate (n+54) 0]

def leading (image : Image) (s : Sum) (ops : List Op) : Bool :=
  decide (image.arity=3 ∧ s.nodes≤2^122 ∧ 0<ops.length ∧ ops.length<32760) &&
  s.valid 3 && safe 3 ops 1 &&
  decide (coeffs ops [front]=s.vec ∧ image.words=wrapped ops s ∧ image.hints=wrappedHints ops)

def Joined (image : Image) (s : Sum) : Prop :=
  ∃ ops, leading image s ops ∧
    ∀ xs : List Nat, xs.length=3 → Typed xs →
      (joined xs s).out=s.checked xs ∧
      (∀ f g z, guarded xs ops f g z ↔ allowed xs s f g ∧ z=joined xs s) ∧
      guarded xs ops (if opening xs<W then 1 else 0)
        (if field (.credit s) xs<W then 1 else 0) (joined xs s)

theorem certifyLead (image : Image) (s : Sum) (ops : List Op)
    (ok : leading image s ops) (common : ∀ xs, opening xs ≤ s.total xs) : Joined image s := by
  refine ⟨ops,ok,?_⟩
  simp only [leading,Bool.and_eq_true,decide_eq_true_eq] at ok
  intro xs _ typed
  have exact := guarded_behavior xs typed ops s ok.2.1
  refine ⟨joined_visible xs typed s ok.1.1.1.2.1 (common xs),exact,?_⟩
  rw [exact]
  refine ⟨?_,rfl⟩
  unfold allowed
  split <;> split <;> omega

#print axioms certifyLead
end Ledger
