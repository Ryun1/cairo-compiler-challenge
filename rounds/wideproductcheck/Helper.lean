namespace Checked.Wide

open Checked.Signed

abbrev half : Int := 2^127
abbrev k : Int := 2^64
def jne := instr 2566 0 (-1) 1
def jmp := instr 263 (-1) (-1) 1
def bump := instr 1031 (-1) (-1) 1
def call := instr 4356 0 1 1

-- Two sign windows, with a sign bit carried between them.
def signs : Words :=
  [jne,5,instr 16387 (-4) (-5) 0,jmp,13,
   instr 18470 0 (-4) 1,W,instr 16386 (-1) (-5) 0,instr 18470 0 (-5) 1,1,
   instr 18502 0 (-4) 1,-1,lit,1,jmp,9,
   bump,1,instr 18470 0 (-5) 1,1,instr 18442 0 (-1) (-4),lit,0,
   jne,5,instr 16385 (-3) (-4) 0,jmp,14,
   instr 18470 0 (-3) 1,W,instr 16384 (-1) (-5) 0,lit,1,
   instr 18468 0 (-6) 1,1,instr 18502 0 (-3) 1,-1,
   instr 18480 (-3) 0 (-6),jmp,8,
   bump,2,instr 18468 0 (-6) 1,1,instr 18442 0 (-1) (-3),copy (-6)]

-- Nine RC writes and the two equalities reconstructing high and low.
def product : Words :=
  [bump,2,instr 18468 2 0 1,W-k,
   instr 18432 1 (-6) 0,instr 18432 (-2) (-7) 1,instr 16384 (-2) (-8) 2,
   instr 18500 0 (-2) 1,k,instr 16432 (-14) (-1) (-4),
   instr 18512 0 (-4) (-8),instr 18512 0 (-4) (-9),
   instr 18468 2 1 1,W-k,
   instr 18432 1 (-12) 3,instr 18432 (-1) (-13) 4,instr 16384 (-3) (-14) 5,
   instr 18500 0 (-3) 1,k,instr 16432 (-5) (-1) (-3),
   instr 18500 0 (-3) 1,k,instr 18480 3 (-7) (-1),
   instr 18468 0 (-1) 1,W-2*k,
   instr 18432 (-1) (-18) 6,instr 18432 (-3) (-19) 7,instr 16384 (-16) (-20) 8,
   instr 16452 (-2) (-4) 1,W,instr 16432 (-1) (-2) (-16),instr 16432 (-17) (-9) (-4)]

def magnitude (neg : Bool) : Words :=
  let bound := half + if neg then 1 else 0
  let rc := instr 16384 (-1) (-22) 9
  [jne,7,instr 18468 (-17) 0 1,bound,rc,jmp,if neg then 16 else 15,
   instr 18468 0 (-17) 1,W-bound,rc,bump,9,
   instr 18468 0 (-31) 1,10,lit,0,lit,0] ++
   (if neg then [instr 18500 0 (-30) 1,-1] else [copy (-30)]) ++
   [ret,instr 18468 0 (-22) 1,10,jmp,if neg then 6 else 31]

-- Nearby add or sub helpers may share the same panic segment builder.
def helper (op : String) : Words :=
  let extra := if op.isEmpty then [] else
    [lit,label ("i128_" ++ op ++ " Underflow"),call,13,ret,
     lit,label ("i128_" ++ op ++ " Overflow"),call,8,ret]
  signs ++ product ++ [instr 518 (-17) (-1) 1,53,instr 518 (-18) (-1) 1,26] ++
    magnitude false ++ magnitude true ++
    [bump,2,instr 18468 0 (-22) 1,9,call,8+extra.length,copy (-9),lit,1,copy (-4),copy (-4),ret] ++
    extra ++ [lit,label "i128_mul Overflow",call,3,ret,
              bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

end Checked.Wide

namespace Checked.Wide
open Checked.Signed

-- The two partial optimizations still call the full helper. In one
-- case the bounded product feeds that call. In the other it moves
-- after the call and stays dead if that call returns a panic.
def partialProduct (late : Bool) : Words :=
  let get := instr 18442 0 (-1)
  let bounded := instr 18506 0 (-5) (-4)
  let d : Int := if late then 1 else 0
  let fail := instr 16384 (-1) (-8-d) 0
  let pass := instr 16384 (-1) (-7-d) 0
  let advance := instr 18468 0 (-16-d) 1
  let restore := copy (-16-d)
  let caught (rel : Int) := [call,rel,advance,1,lit,1,copy (-4),copy (-4),ret]
  let entry := if late then
     [get (-6),get (-3),get (-5),call,59,instr 518 (-3) (-1) 1,49,
      bounded,instr 18480 (-2) 0 (-1)]
    else [get (-6),bounded,get (-3),call,58,instr 518 (-3) (-1) 1,48,
          instr 18480 (-1) 0 (-47)]
  entry ++ [jne,14,jne,7,instr 18468 0 (-3) 1,W+half,fail,jmp,20,
            instr 18468 (-3) 0 1,half,fail,jmp,24,
            instr 18468 0 (-2) 1,half,pass,bump,9,
            advance,1,lit,0,lit,0,copy (-15),ret] ++
    caught 169 ++ caught 165 ++ [bump,12+d,restore,lit,1,restore,restore,ret] ++
    helper "sub"

end Checked.Wide
