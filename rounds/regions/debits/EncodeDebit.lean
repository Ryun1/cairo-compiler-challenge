-- Exact word and hint layout for the debit template. Reuse the
-- instruction packing, carry join and low split from Word.Encode.
namespace Debit.Encode
open Region Word.Encode

-- The signed high subtraction occupies one more AP cell than the
-- sum template. The joined range-check pointer must move with it.
def highSplit : Words :=
  imm 0 (-1) (advance+2+2^9) 22 ++
  [instruction 3 (-7) 0 (assertEq+advance),
   instruction 3 (-8) 1 (assertEq+advance)] ++
  imm (-2) 1 (assertEq+advance+2^6) R ++
  [instruction (-5) (-3) 1 (assertEq+advance+addFlag+16)] ++
  imm (-3) (-1) (assertEq+advance+addFlag) (-(Wide.H : Int)) ++
  jnz (-4) 6 ++ imm (-3) (-1) (assertEq+addFlag) (R-1 : Nat) ++ jump 4 ++
  imm (-3) (-2) (assertEq+addFlag) (R-Wide.H : Nat) ++
  [instruction (-3) (-12) 2 assertEq] ++
  jnz (-2) 14 ++ imm (-1) (-1) (assertEq+addFlag+3) 1 ++
  [instruction (-2) (-7) 0 assertEq] ++ bump 13

def message : Nat :=
  "u256_sub Overflow".toList.foldl (fun x c => x*256 + c.toNat) 0

def exitWords : Words :=
  let step := imm 0 (-20) (assertEq+advance+addFlag)
  step 1 ++ pushConst 0 ++ [push (-21),push (-18),ret] ++
  call 9 ++ step 3 ++ pushConst 1 ++ [push (-4),push (-4),ret] ++
  pushConst message ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1),push (-1)] ++
  imm 0 (-2) (assertEq+advance+addFlag) 1 ++ [ret]

-- Before the last two debt additions we materialize the biased
-- low limb, delaying both source references by one AP cell.
-- Cairo computes c=a-b by asserting a=c+b in the field.
def bytecode (n : Nat) (ops : Code) (lo hi : Nat × Nat) : Words :=
  let arity := 2*(n+1)
  let rc := -((arity+3 : Nat) : Int)
  let used := arity+ops.length
  let arith := assertEq+advance+addFlag
  prefixWords arity arity ops ++
  imm 0 (rc+1) (arith+2) (R*n : Nat) ++
  [addRow arity used 1 lo,addRow arity (used+1) 1 hi,
   instruction (-3) 0 (-2) (arith+16)] ++ splitWords true rc ++ carryWords rc ++
  [instruction 0 (rc+2) (-1) (arith+2+16)] ++
  imm 0 (-12) arith n ++ [instruction (-2) 0 (-1) (arith+16)] ++
  highSplit ++ exitWords

def offsets (n : Nat) : List (Nat × Nat) :=
  let m := 2*n+1
  [(m,1),(m+2,1),(m+40,1),(m+42,1),(m+86,1)]

-- The recovered stream excludes the bias and both subtractions, which
-- are fixed by bytecode. Check all intermediate field operations and
-- both debt totals for all valid limbs of each concrete source.
def equivalent (xs : List Leg) (limbs : List Nat)
    (ops : Code) (lo hi : Nat × Nat) : Prop :=
  let lowOps := ops ++ [lo]
  let allOps := lowOps ++ [hi]
  let values := Region.run limbs allOps
  result (Region.run limbs lowOps) = (xs.map Prod.fst).sum ∧
  result values = (xs.map Prod.snd).sum ∧ bounded P values

def compiled (a : Leg) (n l h : Nat) (out : Option Nat) : Prop :=
  ∃ q r top, Word.LowSplit (sub ((a.1 + R*n)%P) l) q r ∧
    Wide.Split (sub ((a.2+q)%P) ((h+n)%P)) top ∧
    out = top.map (fun v => r+R*v)

theorem checked (a : Leg) (xs : List Leg) (ok : Plan a xs)
    (limbs : List Nat) (ops : Code) (lo hi : Nat × Nat)
    (eq : equivalent xs limbs ops lo hi) (out : Option Nat) :
    compiled a xs.length (result (Region.run limbs (ops++[lo])))
      (result (Region.run limbs ((ops++[lo])++[hi]))) out ↔ out = source a xs := by
  obtain ⟨l,h,_⟩ := eq
  obtain ⟨u,v,cap⟩ := bounds ok
  rw [l,h,← sound_complete ok]
  unfold run low high compiled
  rw [stream_exact _ (by omega),stream_exact _ (by omega)]

#print axioms Debit.Encode.checked
end Debit.Encode
