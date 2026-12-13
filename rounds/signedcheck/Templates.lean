namespace Checked.Signed

abbrev Words := List Int

-- Pre-reduction signed immediates as returned by the assembler.
def instr (flags a b c : Int) :=
  flags*2^48 + (c+32768)*2^32 + (b+32768)*2^16 + (a+32768)

def lit := instr 18438 0 (-1) 1
def ret := instr 8331 (-2) (-1) (-1)
def copy (c : Int) := instr 18450 0 (-1) c
def tag : Words := [lit,0,lit,0]

def binary (sub : Bool) : Words := tag ++
  [if sub then instr 18473 (-4) 0 (-3) else instr 18474 0 (-4) (-3),ret]

def scalar (sub left : Bool) (k : Int) : Words :=
  if sub && left then [lit,k] ++ tag ++ [instr 18472 (-3) 0 (-3),ret]
  else tag ++ [if sub then instr 18469 (-3) 0 1 else instr 18470 0 (-3) 1,k,ret]

def total : Words :=
  [instr 18474 0 (-6) (-5),instr 18472 (-1) 0 (-4)] ++ tag ++
  [instr 18472 0 (-3) (-3),ret]

def reuse : Words :=
  [instr 18473 (-5) 0 (-4),instr 18472 0 (-1) (-3),lit,0,copy (-3),
   instr 18480 (-4) 0 (-3),ret]

def label (s : String) : Int :=
  s.toList.foldl (fun x c => x*256+c.toNat) 0

-- Two distinct consumers. The first returns (a-b, (a-b)+z), the
-- second returns z-(a+b). The wide second operation is checked.
def escapes (w : Nat) (pair : Bool) : Words :=
  let h : Int := 2^(w-1)
  let wide := w == 128
  let cells := if wide then 1 else 2
  let check := instr 16386 (-1) (-6)
  let advance := instr 18470 0 (-6) 1
  let jnz := instr 2566 0 (-1) 1
  let jmp := instr 263 (-1) (-1) 1
  let bump := instr 1031 (-1) (-1) 1
  let call := instr 4356 0 1 1
  let delta := (if wide then 19 else 22) + (if pair then 0 else 1)
  let op := "i" ++ toString w ++ (if pair then "_add " else "_sub ")
  let code := if pair then [instr 18473 (-5) 0 (-4),instr 18472 0 (-1) (-3)]
    else [instr 18474 0 (-5) (-4),instr 18481 (-3) 0 (-1)]
  let upper := if wide then [] else [instr 18468 0 (-3) 1,W-h,check 1]
  let ok := if pair then [copy (-15),copy (-15)] else [lit,0,copy (-15)]
  let err (offset : Int) := [call,offset,advance,1,lit,1,copy (-4),copy (-4),ret]
  code ++ [jnz,14,jnz,7,
    instr 18468 0 (-3) 1,W+h,check 0,jmp,delta,
    instr 18468 (-3) 0 1,h,check 0,jmp,delta+4,
    instr 18468 0 (-2) 1,h,check 0] ++ upper ++
    [bump,10-cells,advance,cells,lit,0] ++ ok ++ [ret] ++ err 18 ++ err 14 ++
    [lit,label (op ++ "Underflow"),call,8,ret,
     lit,label (op ++ "Overflow"),call,3,ret,
     bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

end Checked.Signed
