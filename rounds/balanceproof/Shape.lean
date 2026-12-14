import Split

namespace Ledger
open Checked.Reduction
set_option maxRecDepth 4096

abbrev Words := List Int

def instr (flags a b c : Int) :=
  flags*2^48 + (c+32768)*2^32 + (b+32768)*2^16 + (a+32768)

def Reg.off (n : Nat) : Reg → Int
  | .arg i => i-((n:Int)+2)
  | .prev i => -1-(i:Int)

def Reg.fp : Reg → Int
  | .arg _ => 1
  | .prev _ => 0

def Reg.legal (n depth : Nat) : Reg → Bool
  | .arg i => decide (i<n)
  | .prev i => decide (i<depth)

def Op.legal (n depth : Nat) : Op → Bool
  | .credit a b | .debit a b => a.legal n depth && b.legal n depth
  | .mul a k => a.legal n depth && decide (1<k ∧ k≤2^122)

def safe (n : Nat) : List Op → Nat → Bool
  | [],_ => true
  | op::ops,depth => op.legal n depth && safe n ops (depth+1)

def Op.words (n : Nat) : Op → Words
  | .credit a b => [instr (18480+2*a.fp-8*b.fp) 0 (a.off n) (b.off n)]
  | .debit a b => [instr (18480+a.fp-8*b.fp) (a.off n) 0 (b.off n)]
  | .mul a k => [instr (18500+2*a.fp) 0 (a.off n) 1,k]

def panicText (s : Source) : String :=
  match s with
    | .credit _ => "u128_add Overflow"
    | .debit _ => "u128_sub Overflow"

def message (s : Source) : Nat := (panicText s).toList.foldl (fun x c => x*256+c.toNat) 0

def lit := instr 18438 0 (-1) 1
def ret := instr 8331 (-2) (-1) (-1)
def call := instr 4356 0 1 1
def jump := instr 263 (-1) (-1) 1
def bump := instr 1031 (-1) (-1) 1
def copy (k : Int) := instr 18450 0 (-1) k

def splitWords (rc base onFail : Int) : Words :=
  [
    instr 2566 0 (-1) 1,22,
    instr 18434 3 rc base,instr 18434 3 rc (base+1),
    instr 18500 (-2) 1 1,W,instr 18480 (-5) (-3) 1,
    instr 18468 (-3) (-1) 1,-(A:Int),instr 518 (-4) (-1) 1,6,
    instr 16420 (-3) (-1) 1,(W:Int)-1,jump,4,
    instr 16420 (-3) (-2) 1,(W:Int)-A,instr 16386 (-3) rc (base+2),
    instr 518 (-2) (-1) 1,onFail,
    instr 16423 (-1) (-1) 1,1,instr 16386 (-2) rc base]

-- Success returns [RC+1,0,0,v]. Failure calls a closed literal panic
-- helper and returns [RC+3,1,start,end] for one freshly allocated cell.
def frame (n : Nat) (s : Source) (twice : Bool) : Words :=
  let rc := -((n:Int)+3)
  let update := instr 18470 0 rc 1
  let check := instr 16386 (-1) rc 1
  let leading := splitWords rc 0 (if twice then 30 else 15)
  let exits : Words := if twice then [
    bump,2,instr 18480 1 (-4) (-4),instr 2566 (-1) (-1) 1,7,
    instr 18468 (-1) 0 1,W,check,jump,13,
    check,bump,10,update,2,lit,0,lit,0,copy (-14),ret,
    update,2,jump,4,update,3,call,8,copy (-9)]
    else [bump,13,update,1,lit,0,lit,0,copy (-18),ret,call,9,update,3]
  leading ++ exits ++ [
    lit,1,copy (-4),copy (-4),ret,lit,message s,call,3,ret,
    bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

-- All offsets in these three hint forms are AP-relative. Every
-- operand, bound and output is part of the kernel comparison.
inductive Hint where
  | less (pc : Nat) (x : Int) (bound : Nat) (dst : Int)
  | limbs (pc : Nat) (x : Int) (base : Nat) (q r : Int)
  | allocate (pc : Nat) (dst : Int)
  deriving DecidableEq

def hints (n : Nat) (twice : Bool) : List Hint :=
  [.less n (-1) W 0,.limbs (n+2) (-2) W 3 4] ++
  (if twice then [.less (n+26) 0 W (-1),.allocate (n+63) 0] else [.allocate (n+47) 0])

structure Image where
  arity : Nat
  words : Words
  hints : List Hint

def Sum.valid (n : Nat) : Sum → Bool
  | .arg i => decide (i<n)
  | .plus x y => x.valid n && y.valid n
  | .twice x => x.valid n

def Source.valid (n : Nat) (twice : Bool) : Source → Bool
  | .credit s => s.valid n
  | .debit is => !twice && is.all (·<n)

def check (image : Image) (s : Source) (twice : Bool) (ops : List Op) : Bool :=
  let n := image.arity
  let terms := ops.flatMap (Op.words n)
  decide (0<n ∧ n≤32760 ∧ 0<ops.length ∧ ops.length≤32760 ∧ s.width≤2^122) &&
  s.valid n twice && safe n ops 0 &&
  decide (coeffs ops []=s.vec ∧ image.words=terms ++ frame n s twice ∧
          image.hints=hints terms.length twice)

def honest (twice : Bool) (v f g : Nat) : Prop :=
  f=(if v<W then 1 else 0) ∧
  (twice=true → v<W → g=(if v+v<W then 1 else 0))

def Certified (image : Image) (s : Source) (twice : Bool) : Prop :=
  ∃ ops, check image s twice ops ∧
    ∀ xs : List Nat, xs.length=image.arity → Typed xs →
      let v := field s xs
      (response twice v).out=result twice xs s ∧
      (∀ f g z, Run ops twice xs f g z ↔ accepts twice v f g ∧ z=response twice v) ∧
      (∃ f g, honest twice v f g ∧ Run ops twice xs f g (response twice v))

theorem certify (image : Image) (s : Source) (twice : Bool) (ops : List Op)
    (ok : check image s twice ops) : Certified image s twice := by
  refine ⟨ops,ok,?_⟩
  simp only [check,Bool.and_eq_true,decide_eq_true_eq] at ok
  intro xs _ typed v
  have exact := behavior ops s ok.2.1 twice xs
  refine ⟨visible s twice xs typed ok.1.1.1.2.2.2.2,exact,(if v<W then 1 else 0),(if v+v<W then 1 else 0),⟨rfl,fun _ _ => rfl⟩,?_⟩
  rw [exact]
  refine ⟨?_,rfl⟩
  unfold accepts
  split <;> split <;> omega

#print axioms certify
end Ledger
