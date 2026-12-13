-- Signed assembler words before reduction modulo the Cairo prime.
namespace Narrow.Encode
open Region Word.Encode

def panicWords : Words :=
  pushConst Debit.Encode.message ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1),push (-1)] ++
  imm 0 (-2) (assertEq+advance+addFlag) 1 ++ [ret]

def frame (a : Int) := instruction 0 (-1) a (assertEq+advance+2+8)

-- The typed charge has one nonzero limb. Compare the low difference,
-- then only if it borrowed require a nonzero high balance.
def typedExit (rc : Int) : Words :=
  let arith := assertEq+advance+addFlag
  let check := instruction (-1) rc 0 (assertEq+2)
  let next := imm 0 rc (arith+2) 1
  [instruction (rc+1) 1 (-1) (arith+1+16)] ++
  imm (-1) (-1) (advance+2+2^9) 7 ++ imm 0 (-1) arith R ++
  [check] ++ jump 12 ++ [check] ++ bump 9 ++
  next ++ pushConst 0 ++ [push (-12), frame (rc+2), ret] ++
  imm (rc+2) (-1) (3+2^9) 11 ++ call 19 ++ next ++ pushConst 1 ++
  [push (-4),push (-4),ret] ++ bump 8 ++ next ++ pushConst 0 ++
  [push (-11)] ++ imm (rc+2) 0 (arith+1) 1 ++ [ret] ++ panicWords

-- A full-limb subtotal uses a two-limb subtraction. It can fail on
-- the high comparison or on the subsequent low borrow with zero headroom.
def fieldExit (rc : Int) : Words :=
  let arith := assertEq+advance+addFlag
  let diff (dst rhs pointer off j : Int) :=
    [instruction dst 1 rhs (arith+1+16)] ++
    imm (-1) (-1) (advance+2+2^9) 7 ++ imm 0 (-1) arith R ++
    [instruction (-1) pointer off assertEq] ++ jump j ++
    [instruction (-1) (pointer+1) off assertEq]
  let next := imm 0 (-17) arith 2
  splitWords true rc ++ carryWords rc ++
  diff (rc+2) (-1) (-6) 0 37 ++ diff (rc+1) (-4) (-8) 1 12 ++
  bump 10 ++ next ++ pushConst 0 ++ [push (-13),push (-16),ret] ++
  jnz (-4) 6 ++ imm 0 (-8) arith 2 ++ jump 16 ++
  bump 9 ++ next ++ pushConst 0 ++ [push (-12)] ++
  imm (-16) 0 arith 1 ++ [ret] ++ bump 2 ++ imm 0 (-8) arith 1 ++
  call 8 ++ [push (-9)] ++ pushConst 1 ++ [push (-4),push (-4),ret] ++
  panicWords

def bytecode (n : Nat) (split : Bool) (code : Code) : Words :=
  let arity := n+2
  let rc := -((arity+3 : Nat) : Int)
  prefixWords arity arity code ++ (if split then fieldExit rc else typedExit rc)

def pcs (n : Nat) (split : Bool) : List (Nat × Nat) :=
  let m := n-1
  if split then [(m,1),(m+2,1),(m+37,1),(m+46,1),(m+96,1)]
  else [(m+1,1),(m+44,1)]

def hintText (split : Bool) : List String :=
  let diff := "%{ memory[ap + -1] = memory[ap + 0] < " ++ toString R ++ " %}"
  let tail := [diff,"%{ memory[ap + 0] = segments.add() %}"]
  if split then hints.take 2 ++ [diff] ++ tail else tail

-- Both paths consume exactly the same subtotal. A satisfying two-way
-- split supplies the matching quotient and remainder even for q > 1.
def compiled (a h y : Nat) (split : Bool) (out : Option Nat) : Prop :=
  if split then ∃ q r, Word.LowSplit y q r ∧ out = limbs a h r q
  else out = limbs a h y 0

theorem checked (a h : Nat) (ha : a < R) (xs : List Nat)
    (split : Bool) (safe : xs.sum < P) (typed : split = false → xs.sum < R)
    (out : Option Nat) :
    compiled a h xs.sum split out ↔ out = Subtotal.sequential (a+R*h) xs := by
  unfold compiled
  rw [← Narrow.exact]
  cases split
  · simp only [Bool.false_eq_true, ite_false]
    rw [limbs_exact _ _ _ _ ha (typed rfl),Nat.mul_zero,Nat.add_zero]
  simp only [ite_true]
  constructor
  · rintro ⟨q,r,ls,e⟩
    obtain ⟨v,hr⟩ := (Word.low_exact _ _ _ safe).mp ls
    rw [e,limbs_exact _ _ _ _ ha hr,Nat.add_comm r,Nat.mul_comm R q,← v]
  · intro e
    exact ⟨xs.sum/R,xs.sum%R,Word.low_exists _ safe,
      by rwa [limbs_exact _ _ _ _ ha (Nat.mod_lt _ (by decide)),Nat.mod_add_div]⟩

#print axioms Narrow.Encode.checked
end Narrow.Encode
