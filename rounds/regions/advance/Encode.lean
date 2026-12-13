-- Cursor-specific entry, loop, projection, gas and hint obligations.
-- Share the independent word encoder with the indexed reduction pass.
namespace Advance.Encode
open Index Index.Encode Index.Encode.Shape

def advanceInputs (s : Shape) (offset : Int) : Words :=
  let start := base s + offset
  inc start 1 ++ [frame (start+1)] ++
  (if s = dot then inc (start+2) 1 ++ [frame (start+3)]
   else if s = invoice ∨ s = weighted then [frame (start+2)] else [])

def loopingGas (s : Shape) : Int := choose s 1670 1670 1870 1970 2270

def firstStep (s : Shape) (checked : Bool := false) : Words :=
  let rc := base s
  let read := ins 0 (rc+2) 0 0x4802
  let pre : Words := match s with
    | short | long => []
    | weighted => [read]
    | invoice => [read,ins 0 (-1) (-3) 0x4848]
    | dot => [read] ++ nonempty (-4) 18 ++ [ins 0 (-4) 0 0x4802]
  let term := match s with
    | short | long => read
    | weighted => ins 0 (-7) (-3) 0x4848
    | invoice => ins 0 (-7) (-8) 0x4830
    | dot => ins 0 (-10) (-8) 0x4850
  withdraw rc (firstGas s) (choose s 33 33 35 36 53) ++
  nonempty (rc+2) (choose s 14 14 16 17 34) ++ pre ++
  inc rc 1 ++ [push (choose s (-3) (-3) (-4) (-5) (-6))] ++ put 1 ++
  advanceInputs s 2 ++ [term] ++ call (if s = dot then 34 else 24) ++ [ret] ++
  (if s = dot then fail rc 1 (-13) (if checked then 131 else 145) else []) ++
  inc rc 1 ++ imm 0 (-3) 0x4820 (firstGas s+700) ++ put 0 ++ put 0 ++ put 0 ++
  [ret] ++ call (choose s 103 104 106 107 (if checked then 115 else 129)) ++ inc rc 1 ++ [frame (rc+1)] ++ panicRet


-- The two-head path checks arrays in source order. It forwards the
-- advanced pointers only on the continuation to the recursive call.
def loopStep (s : Shape) : Words :=
  let rc := base s-2
  let pre : Words := match s with
    | short | long => []
    | weighted => [ins 0 (-6) 0 0x4802]
    | invoice => [ins 0 (-6) 0 0x4802,ins 0 (-1) (-4) 0x4848]
    | dot => [ins 0 (-7) 0 0x4802] ++ nonempty (-5) 33 ++ [ins 0 (-5) 0 0x4802]
  let term := match s with
    | short | long => ins 0 (-5) 0 0x4802
    | weighted => ins 0 (-2) (-4) 0x4848
    | invoice => ins 0 (-2) (-3) 0x4830
    | dot => ins 0 (-4) (-2) 0x4850
  let gas := choose s (-5) (-5) (-6) (-7) (-8)
  withdraw rc (loopingGas s) (choose s 78 79 81 82 99) ++
  nonempty (rc+3) (choose s 29 29 31 32 49) ++ pre ++
  imm (rc+2) 0 0x4821 (2^32-1) ++ jnz (-1) 12 ++
  fail rc 1 (gas-7) (choose s 79 80 81 81 98) ++
  [term] ++ inc rc 1 ++ [push gas] ++ inc (rc+2) 1 ++ advanceInputs s 1 ++
  [ins 0 (-3) (base s) 0x4832] ++ call (choose s (-39) (-39) (-41) (-42) (-49)) ++
  [ret] ++ (if s = dot then fail rc 1 (-13) 62 else [])

-- Two-way split for a u128 accumulator. The second form is the
-- felt252-to-u64 downcast with its under-limit check on the miss.
def cast128 (rc : Int) : Words :=
  branch 22 ++ [ins 3 rc 1 0x4802,ins 3 rc 2 0x4802] ++
  imm (-2) 1 0x4840 R ++ [ins (-3) (-3) 1 0x4831] ++
  imm (-3) (-1) 0x4820 (-H) ++ jnz (-4) 6 ++
  imm (-3) (-1) 0x4020 (R-1) ++ jump 4 ++ imm (-3) (-2) 0x4020 (R-H) ++
  [ins (-3) rc 3 0x4002] ++ jnz (-2) 14 ++ imm (-1) (-1) 0x4023 1 ++
  [ins (-3) rc 1 0x4003]

def cast64 (rc : Int) : Words :=
  branch 18 ++ imm (-3) 0 0x4821 (2^64) ++ imm 2 0 0x4840 H ++
  [ins (-2) 1 0 0x4830,ins (-1) rc 1 0x4802] ++
  imm 0 (-2) 0x4820 (R-(2*H+1-2^64)) ++ [ins (-1) rc 2 0x4802,ins (-5) rc 3 0x4002] ++
  imm (-5) (-1) 0x4020 (R-1) ++ jnz (-1) 17 ++ imm (-1) (-1) 0x4023 1 ++
  [ins (-3) rc 1 0x4003] ++ inc (-3) (R-2^64) ++ [check rc 2]

def epilogue (s : Shape) (rc : Int) : Words :=
  call (if s = dot then 15 else 10) ++ inc rc 1 ++ [frame (rc+1)] ++ panicRet ++
  (if s = dot then panic "Index out of bounds" 18 else []) ++
  panic "Out of gas" 13 ++ panic "u32_add Overflow" 8 ++
  panic (if s = short then "u64_add Overflow" else "u128_add Overflow") 3 ++
  imm (-1) (-1) 0x403 1 ++ [ins (-3) (-1) 0 0x4001,push (-1)] ++
  imm 0 (-2) 0x4820 1 ++ [ret]

def finish (s : Shape) : Words :=
  let rc := base s-2
  (if s = short then cast64 rc else cast128 rc) ++
  inc rc (if s = short then 3 else 2) ++
  imm 0 (if s = short then -5 else -4) 0x4820 (loopingGas s + (if s = short then 160 else 430)) ++
  put 0 ++ [frame (-3),frame (rc+2),ret] ++
  fail rc 4 (if s = short then -18 else -17) (if s = dot then 35 else 30) ++
  epilogue s rc

def words (s : Shape) := publicEntry s ++ firstStep s ++ loopStep s ++ finish s

def positions (s : Shape) : List (Nat × Nat) :=
  let a := (publicEntry s).length
  let b := a + (firstStep s).length
  let c := b + (loopStep s).length
  [(a,1),(b,1),(c,1),(c + (if s = short then 4 else 2),1),((words s).length-7,1)]

def hintText (s : Shape) : List String :=
  let gas (n i : Int) := s!"%\{ memory[ap + 0] = {n} <= memory[fp + {i}] %}"
  let project := if s = short then
    ["%{ memory[ap + 0] = (memory[fp + -3] + 0) % PRIME < 18446744073709551616 %}",
    "%{\n(value, scalar) = (memory[ap + -1], 10633823966279327296825105735305134080)\nx = min(value // scalar, 340282366920938463463374607431768211454)\ny = value - x * scalar\nmemory[ap + 0] = x\nmemory[ap + 1] = y\n%}"]
    else ["%{ memory[ap + 0] = memory[fp + -3] < 340282366920938463463374607431768211456 %}",
    "%{ (memory[ap + 3], memory[ap + 4]) = divmod(memory[fp + -3], 340282366920938463463374607431768211456) %}"]
  [gas (firstGas s) (base s+1),gas (loopingGas s) (base s-1)] ++ project ++ ["%{ memory[ap + 0] = segments.add() %}"]

-- A full u64 by u64 product must keep its overflow check in the loop.
-- The accumulator receives the checked value, never a deferred field sum.
def fullProduct : Words :=
  let rc := base dot-2
  publicEntry dot ++ firstStep dot true ++ withdraw rc 2640 85 ++
  nonempty (-7) 68 ++ [ins 0 (-7) 0 0x4802] ++
  nonempty (-5) 52 ++ [ins 0 (-5) 0 0x4802] ++
  [ins 0 (-3) (-1) 0x4850,ins 1 (-3) (-1) 0x4832] ++
  imm (-1) (-1) 0xa02 7 ++ imm (-1) 0 0x4820 R ++ [check rc 1] ++ jump 32 ++
  [check rc 1] ++ imm (rc+2) 0 0x4821 (2^32-1) ++ jnz (-1) 12 ++
  fail rc 2 (-18) 74 ++ inc rc 2 ++ [push (-10)] ++ inc (rc+2) 1 ++
  advanceInputs dot 1 ++ [push (-9)] ++ call (-58) ++ [ret] ++
  fail rc 2 (-18) 54 ++ fail rc 1 (-13) 29 ++
  inc rc 1 ++ imm 0 (-3) 0x4820 3340 ++ put 0 ++
  [frame (-3),frame (rc+2),ret] ++ epilogue dot rc

def fullPositions : List (Nat × Nat) :=
  let a := (publicEntry dot).length
  let b := a + (firstStep dot true).length
  [(a,1),(b,1),(b+24,1),(fullProduct.length-7,1)]

def fullHints : List String :=
  ["%{ memory[ap + 0] = 1970 <= memory[fp + -7] %}",
   "%{ memory[ap + 0] = 2640 <= memory[fp + -9] %}",
   "%{ memory[ap + -1] = memory[ap + 0] < 340282366920938463463374607431768211456 %}",
   "%{ memory[ap + 0] = segments.add() %}"]

-- The branch bit can be arbitrary. Exactly one path satisfies the emitted
-- range check when adding the product to any valid accumulator.
theorem full_check (acc x y flag : Nat)
    (ha : acc < 2^128) (hx : x < 2^64) (hy : y < 2^64) :
    let n := (acc + (x*y)%P)%P
    n = acc+x*y ∧
    ((if flag ≠ 0 then n < 2^128 else (n+P-2^128)%P < 2^128) ↔
        (flag ≠ 0 ↔ acc+x*y < 2^128)) := by
  have prod : x*y < 2^128 := by
    have b := Nat.mul_lt_mul_of_lt_of_le hx (Nat.le_of_lt hy) (by decide)
    omega
  unfold P
  simp only [Nat.mod_eq_of_lt (show x*y < P by unfold P; omega),
             Nat.mod_eq_of_lt (show acc+x*y < P by unfold P; omega)]
  by_cases overflow : 2^128 ≤ acc+x*y
  · have h : (acc+x*y+P-2^128)%P = acc+x*y-2^128 := by
      rw [show acc+x*y+P-2^128 = (acc+x*y-2^128)+P by omega, Nat.add_mod_right]
      exact Nat.mod_eq_of_lt (by unfold P; omega)
    rw [h]
    refine ⟨True.intro, ?_⟩; split <;> omega
  · rw [Nat.mod_eq_of_lt (show acc+x*y+P-2^128 < P by unfold P; omega)]
    unfold P
    refine ⟨True.intro, ?_⟩; split <;> omega

#print axioms Advance.Encode.full_check
end Advance.Encode
