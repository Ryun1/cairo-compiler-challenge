namespace Checked.DivMod
open Translation

-- The nonterminal instruction sequence uses two fresh builtin cells.
-- Keep the four AP cells in the same order as in the original template.
structure Short where
  raw : Check
  shift : Insn
  shifted : Check
  multiply : Insn
  reconstruct : Insn
  deriving DecidableEq

def parseShort (feedQ : Bool) : List Nat → Option Short
  | [a,b,c,d,e,f,g] => do
    if feedQ then
      return ⟨← rcDecode a, ← decode [b,c], ← rcDecode d, ← decode [e,f], ← decode [g]⟩
    else
      return ⟨← rcDecode d, ← decode [a,b], ← rcDecode c, ← decode [e,f], ← decode [g]⟩
  | _ => none

def shortTemplate (feedQ : Bool) (x ptr : Ref) (idx : Int) (d : Nat) : Short :=
  let mul : Insn := ⟨ap 0,ap (-3),.imm d,true,true⟩
  let add : Insn := ⟨x.move 4,ap (-1),.cell (ap (-3)),false,false⟩
  if feedQ then
    ⟨⟨ap 1,ptr,idx⟩, ⟨ap 1,ap 0,.imm (W-d),false,true⟩,
     ⟨ap 0,ptr.move 2,idx+1⟩,mul,add⟩
  else
    ⟨⟨ap (-2),ptr.move 2,idx+1⟩, ⟨ap 2,ap 1,.imm (W-d),false,true⟩,
     ⟨ap 1,ptr.move 1,idx⟩,mul,add⟩

def Short.holds (c : Short) (feedQ : Bool) (m : Mem) : Prop :=
  c.raw.dst.read m (if feedQ then 0 else 2) < W ∧
  c.shift.holds m (if feedQ then 1 else 0) ∧
  c.shifted.dst.read m (if feedQ then 2 else 1) < W ∧
  c.multiply.holds m 3 ∧ c.reconstruct.holds m 4

def stage (feedQ : Bool) (d : Nat) (m : Mem) : Stage :=
  ⟨d,feedQ,m (ap 0),m (ap 1),m (ap 2),m (ap 3)⟩

theorem short_ok (feedQ : Bool) (x ptr : Ref) (idx : Int) (d : Nat) (m : Mem) :
    (shortTemplate feedQ x ptr idx d).holds feedQ m ↔
    (stage feedQ d m).test false (x.read m 0) := by
  cases feedQ <;>
    simp only [shortTemplate,Short.holds,Insn.holds,Ref.stable,stage,Stage.test,
               Bool.false_eq_true,↓reduceIte,false_implies,true_and] <;> rfl

-- The unchanged final instruction group supplies the terminal check.
theorem last_ok (x ptr : Ref) (idx : Int) (d : Nat) (m : Mem) :
    (template x ptr idx d).holds m ↔ chain false (x.read m 0) [stage false d m] := by
  rw [interpret,chain,chain]
  simp [stage,Stage.test,Stage.next,constraints,and_left_comm,and_comm]

#print axioms short_ok
#print axioms last_ok
end Checked.DivMod
