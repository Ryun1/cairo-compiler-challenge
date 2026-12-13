-- Independently pack the instruction offsets, flags and immediate words
-- of the two-split program. Offsets are signed and biased by 2^15.
-- Signed immediates match the assembler representation before reduction.
namespace Word.Encode
open Region
abbrev Words := List Int

def instruction (dst a b flags : Int) : Int :=
  dst + 32768 + 65536 * (a + 32768 + 65536 * (b + 32768 + 65536 * flags))

def assertEq : Int := 2^14
def advance : Int := 2^11
def addFlag : Int := 2^5

def imm (d a flags value : Int) : Words :=
  [instruction d a 1 (flags + 4), value]

def operand (arity used delay k : Nat) : Int :=
  if k < arity then -((arity+2-k : Nat) : Int) else -((used+delay-k : Nat) : Int)

-- An add materializes its result at AP, reading either an untouched
-- parameter from FP or a previous result from AP. The last high add
-- is deferred across the equal-height nine-cell carry join.
def addRow (arity used delay : Nat) (op : Nat × Nat) : Int :=
  let (x,y) := op
  let flags := assertEq + advance + addFlag + (if x < arity then 2 else 0)
    + (if y < arity then 8 else 16)
  instruction 0 (operand arity used delay x) (operand arity used delay y) flags

def prefixWords (arity used : Nat) : Code → Words
  | [] => []
  | op::rest => addRow arity used 0 op :: prefixWords arity (used+1) rest

def push (a : Int) : Int := instruction 0 (-1) a (assertEq+advance+2+16)
def pushConst := imm 0 (-1) (assertEq+advance+2)
def jnz (dst offset : Int) := imm dst (-1) (2+2^9) offset
def jump := imm (-1) (-1) (3+2^8)
def bump := imm (-1) (-1) (3+2^10)
def call := imm 0 1 (2^12+2^8)
def ret := instruction (-2) (-1) (-1) (2^13+2^7+8+3)

-- At the first split RC is a frame parameter. At the second split
-- the joined pointer moves away from AP as the split allocates cells.
def splitWords (low : Bool) (rc : Int) : Words :=
  let pointer (ap : Int) := if low then rc else ap
  let frame := if low then 2 else 0
  imm 0 (-1) (advance+2+2^9) 22 ++
  [instruction 3 (pointer (-6)) 0 (assertEq+advance+frame),
   instruction 3 (pointer (-7)) 1 (assertEq+advance+frame)] ++
  imm (-2) 1 (assertEq+advance+2^6) R ++
  [instruction (-5) (-3) 1 (assertEq+advance+addFlag+16)] ++
  imm (-3) (-1) (assertEq+advance+addFlag) (-(Wide.H : Int)) ++
  jnz (-4) 6 ++ imm (-3) (-1) (assertEq+addFlag) (R-1 : Nat) ++ jump 4 ++
  imm (-3) (-2) (assertEq+addFlag) (R-Wide.H : Nat) ++
  [instruction (-3) (pointer (-11)) 2 (assertEq+frame)] ++
  jnz (-2) 14 ++ imm (-1) (-1) (assertEq+addFlag+3) 1 ++
  [instruction (-2) (pointer (-6)) 0 (assertEq+frame)] ++
  bump (if low then 5 else 13)

def carryWords (rc : Int) : Words :=
  let step := imm 0 rc (assertEq+advance+addFlag+2)
  step 1 ++ [push (-8)] ++ pushConst 0 ++ jump 6 ++
  step 3 ++ [push (-2),push (-4)]

def panic : Nat :=
  "u256_add Overflow".toList.foldl (fun x c => x*256 + c.toNat) 0

def returns : Words :=
  let step := imm 0 (-19) (assertEq+advance+addFlag)
  step 1 ++ pushConst 0 ++ [push (-20),push (-18),ret] ++
  call 9 ++ step 3 ++ pushConst 1 ++ [push (-4),push (-4),ret] ++
  pushConst panic ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1),push (-1)] ++
  imm 0 (-2) (assertEq+advance+addFlag) 1 ++ [ret]

def program (arity : Nat) (ops : Code) (hi : Nat × Nat) : Words :=
  let rc := -((arity+3 : Nat) : Int)
  prefixWords arity arity ops ++ splitWords true rc ++ carryWords rc ++
  [addRow arity (arity+ops.length) 9 hi,
   instruction 0 (-1) (-2) (assertEq+advance+addFlag+16)] ++
  splitWords false rc ++ returns

def hintOffsets (n : Nat) : List (Nat × Nat) :=
  [(n,1),(n+2,1),(n+38,1),(n+40,1),(n+84,1)]

def hints : List String :=
  let pair := ["%{ memory[ap + 0] = memory[ap + -1] < " ++ toString R ++ " %}",
    "%{ (memory[ap + 3], memory[ap + 4]) = divmod(memory[ap + -2], " ++ toString R ++ ") %}"]
  pair ++ pair ++ ["%{ memory[ap + 0] = segments.add() %}"]

def equivalent (source limbs : List Nat) (ops code : Code) (hi : Nat × Nat) : Prop :=
  let old := Region.run source ops
  let sums := Region.run limbs (code ++ [hi])
  let low := result (Region.run limbs code)
  let high := result sums
  result old = low+R*high ∧
  (bounded M old ↔ result old < M) ∧
  bounded P sums ∧ low < 2^250 ∧ high < 2^250

end Word.Encode

namespace Word.Encode
open Region Wide

-- The arithmetic stream recovered from assembled words has now been
-- verified independently. Link its exact aggregate values to both
-- split branches, including arbitrary valid quotient hints.
theorem split_result (l h : Nat) (low : l < 2^250) (high : h < 2^250)
    (out : Option Nat) : Word.run l h out ↔
    out = if l+R*h < M then some (l+R*h) else none := by
  have field : 2^250 + 2^122 < P := by decide
  have small : l < P := by omega
  have branch (q r : Nat) (ls : LowSplit l q r) :
      h+q < P ∧ (h+q)*R+r = l+R*h ∧ (h+q<R ↔ l+R*h<M) := by
    obtain ⟨e,b⟩ := (low_exact _ _ _ small).mp ls
    have carry : q < 2^122 := by simp only [R,Nat.reducePow] at *; omega
    exact ⟨by omega,by rw [Nat.add_mul,Nat.mul_comm R]; omega,
      by simp only [M,R,Nat.reducePow,Nat.reduceMul] at *; omega⟩
  constructor
  · rintro ⟨q,r,upper,ls,hs,e⟩
    obtain ⟨safe,value,fits⟩ := branch _ _ ls
    rw [Nat.mod_eq_of_lt safe, split_spec _ safe] at hs
    rw [e,hs]
    simp only [fits]
    split <;> simp [value]
  · intro e
    have ls := low_exists l small
    obtain ⟨safe,value,fits⟩ := branch _ _ ls
    let upper := if h+l/R<R then some (h+l/R) else none
    refine ⟨l/R,l%R,upper,ls,?_,?_⟩
    · rw [Nat.mod_eq_of_lt safe, split_spec _ safe]
    · rw [e]
      simp only [upper,fits]
      split <;> simp [value]

theorem checked (source limbs : List Nat) (ops code : Code) (hi : Nat × Nat)
    (eq : equivalent source limbs ops code hi) (out : Option Nat) :
    let old := Region.run source ops
    let low := result (Region.run limbs code)
    let high := result (Region.run limbs (code ++ [hi]))
    Word.run low high out ↔
      ((bounded M old ∧ out = some (result old)) ∨ (¬ bounded M old ∧ out = none)) := by
  obtain ⟨value,fits,_,l,h⟩ := eq
  simp only [split_result _ _ l h,←value,fits]
  split <;> rename_i test <;> simp [test]

#print axioms Word.Encode.checked
end Word.Encode
