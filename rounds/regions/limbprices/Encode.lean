-- Reconstruct the release words for both consumers of the product.
namespace Limbs.Encode
open Word.Encode

def mul (rate : Option Nat) : Words :=
  let flags := assertEq + advance + 2^6 + 2
  match rate with
  | .none => [instruction 0 (-4) (-3) (flags+8)]
  | .some n => imm 0 (-3) flags n

def panicWord : Nat := "u128_mul Overflow".toList.foldl (fun v c => v*256+c.toNat) 0

def panicCode : Words :=
  pushConst panicWord ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1),push (-1)] ++
  imm 0 (-2) (assertEq+advance+addFlag) 1 ++ [ret]

def code (rate : Option Nat) (wide : Bool) : Words :=
  let rc := if rate.isSome then (-4 : Int) else -5
  let step := imm 0 rc (assertEq+advance+addFlag+2)
  let split := splitWords true rc
  mul rate ++
  if wide then
    -- Return the two limbs in ABI order.
    split.take 18 ++ jnz (-2) 13 ++ split.drop 20 ++
    step 1 ++ [push (-8)] ++ pushConst 0 ++ [ret] ++
    step 3 ++ [push (-2),push (-4),ret]
  else
    -- Pass through (high,low) and test high before reconstructing
    -- the checked result or the original panic packet.
    split ++ step 1 ++ pushConst 0 ++ [push (-9)] ++ jump 6 ++
    step 3 ++ [push (-3),push (-3)] ++ jnz (-2) 11 ++
    bump 8 ++ [push (-11)] ++ pushConst 0 ++ pushConst 0 ++ [push (-12),ret] ++
    call 8 ++ [push (-11)] ++ pushConst 1 ++ [push (-4),push (-4),ret] ++ panicCode

def sites (rate : Option Nat) (wide : Bool) : List (Nat × Nat) :=
  let n := if rate.isSome then 2 else 1
  [(n,1),(n+2,1)] ++ if wide then [] else [(n+60,1)]

def recipe (wide : Bool) : List String :=
  hints.take 2 ++ if wide then [] else hints.drop 4

end Limbs.Encode
