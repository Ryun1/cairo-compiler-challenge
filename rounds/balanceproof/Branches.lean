import Control

namespace Ledger.Control
open Checked.Reduction

def update := instr 18470 0 (-6) 1

def allocator : Words :=
  [bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

def panicPacket : Words := [lit,1,copy (-4),copy (-4),ret]

def checkpoint : Nat := "checkpoint".toList.foldl (fun x c => x*256+c.toNat) 0

def bridge : Kind → Words
  | .middle => [instr 519 (-3) (-1) 1,13,bump,9,call,61,update,1] ++ panicPacket
  | .observe => []
  | .restore =>
    let rc := instr 16386 (-1) (-6) 1
    [instr 18472 1 (-2) (-3),instr 2566 (-1) (-1) 1,7,
      instr 18468 (-1) 0 1,W,rc,jump,43,rc]

def exits (k : Kind) : Words :=
  let wrapped : Words :=
    match k with
      | .middle => [update,4,jump,6,bump,3,update,3,call,13,copy (-9)]
      | .observe => [update,4,jump,6,bump,3,update,3,call,8,copy (-9)]
      | .restore => [update,5,jump,17,bump,8,call,21,update,2] ++ panicPacket ++
                    [bump,5,update,3,call,13,copy (-9)]
  let other : Words :=
    match k with
      | .middle => [lit,checkpoint,call,8,ret]
      | .observe => []
      | .restore => [lit,message (.credit (.arg 0)),call,8,ret]
  [bump,14,update,if k=.restore then 3 else 2,lit,0,lit,0,
   copy (if k=.observe then -22 else -19),ret] ++ wrapped ++ panicPacket ++
   other ++ [lit,message (.debit []),call,3,ret] ++ allocator

def words (k : Kind) : Words :=
  let skip : Int := match k with | .middle => 58 | .observe => 45 | .restore => 65
  let charge := if k=.restore then -4 else (-3:Int)
  let principal := if k=.restore then -2 else (-3:Int)
  let checks := if k=.restore then 2 else (1:Int)
  [instr 18502 0 (-4) 1,5,instr 18481 (-5) 0 (-1)] ++ splitWords (-6) 0 skip ++
  bridge k ++ [instr 18502 0 charge 1,5,instr 18480 principal 0 (-1)] ++
  splitWords (-6) checks 15 ++ exits k

def records (k : Kind) : List Hint :=
  let pair (n : Nat) : List Hint := [.less n (-1) W 0,.limbs (n+2) (-2) W 3 4]
  pair 3 ++ match k with
    | .middle => pair 42 ++ [.allocate 101 0]
    | .observe => pair 29 ++ [.allocate 83 0]
    | .restore => [.less 27 0 W (-1)] ++ pair 38 ++ [.allocate 108 0]

def check (image : Image) (k : Kind) :=
  decide (image.arity=3 ∧ image.words=words k ∧ image.hints=records k)

def Certified (image : Image) (k : Kind) :=
  check image k ∧ ∀ b x y, b<W → x<W → y<W →
    (trace k b x y).packet=policy k b x y ∧ ∀ z, Run k b x y z ↔ z=trace k b x y

theorem certify (image : Image) (k : Kind) (ok : check image k) : Certified image k :=
  ⟨ok,fun b x y hb hx hy => ⟨visible k b x y hb hx hy,exact k b x y hb hx hy⟩⟩

#print axioms certify
end Ledger.Control
