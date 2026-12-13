namespace Invoice
open Checked.Signed

-- The arithmetic comparison block per update has 18 words on i128
-- and 21 otherwise. Only the normal edge uses a second RC on smaller
-- widths. Reconstruct every relocation from the count of later blocks.
def spine (w n : Nat) (debit condensed : Bool) : Words :=
  let h : Int := 2^(w-1)
  let wide := w == 128
  let m := if condensed then 1 else n
  let cells : Int := if wide then 1 else 2
  let base : Int := -3-(n:Int)
  let first := base+1
  let check := instr 16386 (-1) (base-1)
  let advance := instr 18470 0 (base-1) 1
  let jnz := instr 2566 0 (-1) 1
  let jmp := instr 263 (-1) (-1) 1
  let bump := instr 1031 (-1) (-1) 1
  let call := instr 4356 0 1 1
  let preamble := if condensed then
    [instr 18474 0 first (first+1)] ++
      (List.range (n-2)).map (fun (i : Nat) => instr 18472 0 (-1) (first+2+(i:Int)))
    else []
  let step (i : Nat) :=
    let left : Int := (m-1-i:Nat)
    let arg := first+(i:Int)
    let rc := (i:Int)*cells
    let v := -2-cells
    let compute :=
      if condensed then
        if debit then instr 18481 base 0 (-1) else instr 18482 0 base (-1)
      else if i=0 then
        if debit then instr 18473 base 0 arg else instr 18474 0 base arg
      else if debit then instr 18472 v 0 arg else instr 18472 0 v arg
    let epilogues := if left=0 then 0 else 22*left-4
    let target := (15+3*cells)*(left+1)+10+epilogues
    let next := if left=0 then 9 else 11
    [compute,jnz,14,jnz,7,
     instr 18468 0 (-3) 1,W+h,check rc,jmp,target-8,
     instr 18468 (-3) 0 1,h,check rc,jmp,target+next-13,
     instr 18468 0 (-2) 1,h,check rc] ++
    (if wide then [] else [instr 18468 0 (-3) 1,W-h,check (rc+1)])
  let failure (i : Nat) :=
    let left : Int := (m-1-i:Nat)
    let pad := if left=0 then [] else [bump,(2+cells)*left]
    let err (k : Int) :=
      pad ++ [call,k+22*(i:Int),advance,1+cells*(i:Int),lit,1,copy (-4),copy (-4),ret]
    err (if left=0 then 18 else 20) ++ err 14
  let op := "i" ++ toString w ++ (if debit then "_sub " else "_add ")
  preamble ++ (List.range m).flatMap step ++
    [bump,10-cells,advance,cells*(m:Int),lit,0,lit,0,copy (-15),ret] ++
    (List.range m).reverse.flatMap failure ++
    [lit,label (op ++ "Underflow"),call,8,ret,
     lit,label (op ++ "Overflow"),call,3,ret,
     bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

end Invoice
