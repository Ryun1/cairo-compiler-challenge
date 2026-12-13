-- Complete signed assembler templates. Shared packers are in
-- ../u256/Encode.lean. Both public and private functions take
-- (rc, gas, cursor, end, low, high). A private success returns
-- the terminal span, both current balance cells and two zeros.
namespace Conserved.Encode
open Region Word.Encode

def plus := assertEq + advance + addFlag
def frame (a : Int) := instruction 0 (-1) a (assertEq+advance+2+8)
def frameAdd (a v : Int) := imm 0 a (plus+2) v
def rc := frameAdd (-8)
def apAdd (a v : Int) := imm 0 a plus v
def check (a b : Int) := instruction (-1) a b assertEq
def frameCheck (b : Int) := instruction (-1) (-8) b (assertEq+2)
def difference (lhs rhs : Int) : Words :=
  [instruction lhs 1 rhs (plus+1+16)] ++
  imm (-1) (-1) (advance+2+2^9) 7 ++ apAdd (-1) R

def outerError (offset : Int) : Words :=
  [push offset, push offset] ++ pushConst 1 ++ pushConst 0 ++ pushConst 0 ++
  [push (-7), push (-7), ret]

-- PC 0. Recover opening minus remaining on success. High limb
-- first, then the low limb with the high borrow adjustment.
-- Forward a loop failure unchanged at PC 75.
def entry (wide : Bool) : Words :=
  [frame (-8), frame (-7), frame (-6), frame (-5), frame (-4), frame (-3)] ++
  call 80 ++ jnz (-7) 67 ++
  difference (-3) (-3) ++ [check (-12) 0] ++ jump 42 ++ [check (-11) 0] ++
  difference (-4) (-6) ++ [check (-14) 1] ++ jump 14 ++ [check (-13) 1] ++
  apAdd (-13) 2 ++ apAdd (-13) 1500 ++ pushConst 0 ++
  [push (-11), push (-11), push (-6), push (-9), ret] ++
  jnz (-4) 7 ++ apAdd (-14) 2 ++ [push (-14)] ++ jump 18 ++
  apAdd (-14) 2 ++ apAdd (-14) 1200 ++ pushConst 0 ++
  [push (-12), push (-12), push (-6)] ++ imm (-10) 0 plus 1 ++ [ret] ++
  apAdd (-12) 1 ++ apAdd (-12) 570 ++ call (if wide then 145 else 126) ++
  outerError (-10) ++ outerError (-9)

def charge (wide : Bool) : Int := if wide then 2610 else 2140

-- PC 86. Retain the gas guard before the iterator emptiness test.
def header (wide : Bool) : Words :=
  imm 0 (-1) (advance+2+2^9) 7 ++
  frameAdd (-7) ((R : Int)-charge wide) ++ [frameCheck 0] ++
  jump (if wide then 98 else 79) ++ imm (-7) 0 (plus+1) (charge wide) ++
  [frameCheck 0, instruction (-5) 0 (-6) (plus+1+8)] ++
  jnz (-1) 4 ++ jump (if wide then 75 else 56)

def load (limb offset fail : Int) : Words :=
  [instruction 0 (-6) limb (assertEq+advance+2)] ++
  difference (limb-4) (-1) ++ [frameCheck offset] ++ jump fail ++ [frameCheck offset]

def innerError : Words :=
  pushConst 1 ++ pushConst 0 ++ pushConst 0 ++ pushConst 0 ++ pushConst 0 ++
  [push (-9), push (-9), ret]

def advanceSpan (stride : Int) : Words :=
  frameAdd (-6) stride ++ [frame (-5), push (-5)]

-- PCs 101 onward. A one-cell item has an implicit zero high word.
-- Both successful paths tail-call the same loop entry at PC 86.
def small : Words :=
  load 0 1 15 ++ rc 2 ++ apAdd (-6) 300 ++ advanceSpan 1 ++
  [frame (-3)] ++ call (-34) ++ [ret] ++
  imm (-3) (-1) (3+2^9) 20 ++ call 63 ++ rc 2 ++ [push (-15)] ++ innerError ++
  rc 2 ++ [push (-7)] ++ advanceSpan 1 ++ imm (-3) 0 (plus+1) 1 ++
  call (-66) ++ [ret]

def large : Words :=
  load 1 1 45 ++ load 0 2 15 ++ rc 3 ++ apAdd (-9) 300 ++ advanceSpan 2 ++
  [push (-9)] ++ call (-44) ++ [ret] ++
  jnz (-5) 8 ++ rc 3 ++ apAdd (-10) 970 ++ jump 18 ++
  rc 3 ++ [push (-10)] ++ advanceSpan 2 ++ imm (-10) 0 plus 1 ++
  call (-64) ++ [ret] ++
  rc 2 ++ apAdd (-7) 1640 ++ call 50 ++ [push (-10), push (-10)] ++ innerError

def message (s : String) : Nat :=
  s.toList.foldl (fun x c => x*256 + c.toNat) 0

def done (wide : Bool) : Words :=
  rc 1 ++ apAdd (-3) (charge wide+700) ++ pushConst 0 ++
  [frame (-6), frame (-5), frame (-4), frame (-3)] ++
  pushConst 0 ++ pushConst 0 ++ [ret] ++
  call 23 ++ rc 1 ++ [frame (-7)] ++ innerError ++
  pushConst (message "u256_sub Overflow") ++ call 8 ++ [ret] ++
  pushConst (message "Out of gas") ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1), push (-1)] ++ apAdd (-2) 1 ++ [ret]

def bytecode (wide : Bool) : Words :=
  entry wide ++ header wide ++ (if wide then large else small) ++ done wide

def pcs (wide : Bool) : List (Nat × Nat) :=
  [(11,1),(20,1),(86,1),(103,1)] ++
  (if wide then [(113,1),(217,1)] else [(198,1)])

def hints (wide : Bool) : List String :=
  let diff := "%{ memory[ap + -1] = memory[ap + 0] < " ++ toString R ++ " %}"
  let gas := "%{ memory[ap + 0] = " ++ toString (charge wide) ++ " <= memory[fp + -7] %}"
  [diff,diff,gas,diff] ++ (if wide then [diff] else []) ++ ["%{ memory[ap + 0] = segments.add() %}"]

-- Lift the arithmetic in both retained subtractions, independently
-- of packing. The limb equations and range-checked borrow alternative
-- are verified in Narrow.limbs_exact and Narrow.difference_exact.
def subtract (lhs rhs : Nat) :=
  Narrow.limbs (lhs%R) (lhs/R) (rhs%R) (rhs/R)

theorem sub_exact (lhs rhs : Nat) :
    subtract lhs rhs = if rhs ≤ lhs then some (lhs-rhs) else none := by
  unfold subtract
  rw [Narrow.limbs_exact _ _ _ _ (Nat.mod_lt _ (by decide)) (Nat.mod_lt _ (by decide)),
      Nat.mod_add_div, Nat.mod_add_div]
  rfl

-- The small path reads one cell with no high subtraction. Widths
-- through u128 have the same arithmetic when the amount fits R.
theorem small_exact (lhs rhs : Nat) (valid : rhs < R) :
    Narrow.limbs (lhs%R) (lhs/R) rhs 0 = subtract lhs rhs := by
  unfold subtract
  rw [Nat.div_eq_of_lt valid, Nat.mod_eq_of_lt valid]

-- A private result contains only the remaining balance. PC 0 recovers
-- the public pair. No intermediate credit is observed.
def run (opening : Nat) : List Nat → Nat → Nat → Result
  | [], balance, i =>
    match subtract opening balance with
    | some paid => .ok balance paid
    | none => .debit i
  | x::xs, balance, i =>
    match subtract balance x with
    | some remaining => run opening xs remaining (i+1)
    | none => .debit i

theorem lifted (opening : Nat) (xs : List Nat) (balance i : Nat) :
    run opening xs balance i = fused opening xs balance i := by
  induction xs generalizing balance i with
  | nil =>
    rw [run, sub_exact, fused]
    by_cases h : balance ≤ opening <;> simp [h]
  | cons x xs ih =>
    rw [run, sub_exact, fused]
    by_cases h : x ≤ balance <;> simp [h, ih]

theorem equivalent (opening : Nat) (valid : opening < 2^256) (xs : List Nat) :
    run opening xs opening 0 = original (2^256-1) xs opening 0 0 := by
  rw [lifted, closed _ _ (by omega)]

#print axioms Conserved.Encode.small_exact
#print axioms Conserved.Encode.equivalent
end Conserved.Encode
