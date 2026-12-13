namespace Checked.Reduction

-- Independent word template. The first instruction sees the five stack
-- cells [range check, gas, first, end, sum]. Each successful load moves
-- AP twice. The accumulator is the previous entry except on load zero.
def loadPair (i : Nat) : List Int :=
  [op 18432 0 (-8 - 2*(i:Int)) i,
   op 18480 0 (if i = 0 then -7 else -2) (-1)]

def chunkWords (k delta : Nat) : List Int :=
  let n := (k : Int)
  let debit := 1440 + 200*n
  [op 2566 0 (-1) 1,7,op 18468 0 (-5) 1,(W:Int)-debit,
   op 16384 (-1) (-7) 0, op 263 (-1) (-1) 1,25+2*n,
   op 18468 (-5) 0 1,debit,op 16384 (-1) (-7) 0,
   op 2566 0 (-1) 1,8,
   op 18480 (-6) 0 (-5), op 18468 0 (-1) 1,n-1,
   op 16384 (-1) (-10) 1,op 263 (-1) (-1) 1,26+2*n,
   op 18468 1 (-6) 1,n,op 18480 (-6) (-1) 0,op 16384 (-2) (-10) 1] ++
  (List.range k).flatMap loadPair ++
  [op 18468 0 (-10-2*n) 1,2,op 18450 0 (-1) (-5-2*n),
   op 18450 0 (-1) (-3-2*n),op 18450 0 (-1) (-10-2*n),
   op 18450 0 (-1) (-5),op 263 (-1) (-1) 1,-28-2*n,
   op 4356 0 1 1,delta,op 18468 0 (-15) 1,1,op 18450 0 (-1) (-15),
   op 18438 0 (-1) 1,1,op 18438 0 (-1) 1,0,
   op 18450 0 (-1) (-6),op 18450 0 (-1) (-6),op 8331 (-2) (-1) (-1),
   op 18468 0 (-10) 1,2,op 18468 0 (-5) 1,200*n,
   op 18450 0 (-1) (-10),op 18450 0 (-1) (-10),op 18450 0 (-1) (-10)]

theorem cost_on_remainder (k : Nat) :
    1440 + 200*k - 200*k = 1440 := by omega

end Checked.Reduction
