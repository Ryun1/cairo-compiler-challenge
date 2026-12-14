import Branches

namespace Ledger

def change (image : Image) (pc bit : Nat) :=
  { image with words := image.words.modify pc fun x => if x<0 then -Int.ofNat (x.natAbs ^^^ (1 <<< bit))
     else Int.ofNat (x.natAbs ^^^ (1 <<< bit)) }

def omitHint (image : Image) (i : Nat) :=
  { image with hints := image.hints.eraseIdx i }

def audit (image : Image) (test : Image → Bool) :=
  test image &&
  (List.range image.words.length).all (fun i =>
    !(test (change image i 0)) && !(test (change image i 63))) &&
  (List.range image.hints.length).all (fun i => !(test (omitHint image i)))

-- Simulate a different lowering and corresponding bytecode at once.
-- Rejection here requires more than comparing to unchanged words.
def reemit (arity : Nat) (s : Source) (twice : Bool) (ops : List Op) : Image :=
  let terms := ops.flatMap (Op.words arity)
  ⟨arity,terms++frame arity s twice,hints terms.length twice⟩

end Ledger

namespace Ledger
open Checked.Reduction

-- A debit short by one reaches the unique final high-limb row. A
-- forged encoding of a small v as v+P cannot satisfy the same checks.
theorem ceiling (flag : Nat) (z : Reply) :
    Split (P-1) flag z ↔ flag=0 ∧ z=⟨none,[A,0,W-1]⟩ := by
  have high : (P-1)/W=A := by decide
  have low : (P-1)%W=0 := by decide
  have wide : ¬P-1<W := by decide
  rw [split _ _ (by decide)]
  rw [first,ite_eq_right wide,failed,high,low]
  simp only [wide,iff_false,ite_true,Nat.zero_add]
  simp

theorem noLift (v q r : Nat) (lift : q*W+r=v+P) : ¬ overflow v q r := by
  intro bad
  obtain ⟨_,_,_,eq⟩ := (overflow_spec ..).mp bad
  have : 0<P := by decide
  omega

-- An emitted coefficient over the current cap must fail even if the
-- rest of the code, including its reconstructed suffix, is rebuilt.
theorem beyond (s : Sum) :
    let k := 2^122+1
    let ops := [Op.mul (.arg 0) k]
    check (reemit 1 (.credit s) false ops) (.credit s) false ops=false := by
  simp [check,safe,Op.legal,Reg.legal,reemit]

#print axioms ceiling
#print axioms noLift
#print axioms beyond
end Ledger
