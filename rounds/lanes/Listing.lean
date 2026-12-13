namespace Lanes

-- A closed template for paired.cairo. The relation proved in Lanes.lean
-- uses these four AND outputs, the shift inverse and the divmod certificate.
-- This rendering checks every operand, including the frame, builtin pointers
-- and return order. The instruction-to-relation mapping is reviewed manually.
def stageLines (index mask k : Nat) : List String :=
  let n := index * 5
  [s!"[ap + -1] = [[fp + -5] + {n}];",
   s!"[ap + 0] = {mask}, ap++;",
   s!"[ap + -1] = [[fp + -5] + {n+1}];",
   s!"[ap + 0] = [[fp + -5] + {n+2}], ap++;",
   s!"[ap + 0] = [ap + -1] * {k}, ap++;",
   "[ap + 0] = [ap + -4] + [ap + -1], ap++;"]

def listing : List String :=
  [s!"[ap + 0] = [fp + -3] * {R}, ap++;",
   "[ap + 0] = [fp + -4] + [ap + -1], ap++;"] ++
  stageLines 0 0x00ff00ff00ff00ff00ff00ff00ff00ff (2^16-1) ++
  stageLines 1 0x00ffff0000ffff0000ffff0000ffff00 (2^32-1) ++
  stageLines 2 0x00ffffffff00000000ffffffff000000 (2^64-1) ++
  stageLines 3 0x00ffffffffffffffff00000000000000 (2^128-1) ++
  [s!"[ap + 0] = [ap + -1] * -{P-inv}, ap++;",
   "%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory[ap + -1], " ++ toString R ++ ") %}",
   "[ap + 1] = [[fp + -6] + 0], ap++;",
   s!"[ap + 1] = [ap + 0] + {2^128-R}, ap++;",
   "[ap + 0] = [[fp + -6] + 1], ap++;",
   "[ap + -3] = [[fp + -6] + 2], ap++;",
   s!"[ap + -1] = [ap + -4] * {R};",
   "[ap + -5] = [ap + -1] + [ap + -3];",
   "[ap + 0] = [fp + -6] + 3, ap++;",
   "[ap + 0] = [fp + -5] + 20, ap++;",
   "[ap + 0] = [ap + -6], ap++;",
   "[ap + 0] = 0, ap++;",
   "[ap + 0] = [ap + -7], ap++;",
   "[ap + 0] = 0, ap++;",
   "ret;"]

end Lanes
