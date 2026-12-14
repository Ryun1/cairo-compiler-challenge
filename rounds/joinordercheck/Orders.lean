namespace Chosen

inductive Result where
  | value (x : Int)
  | pair (x y : Int)
  | recorded (x y cell : Int)
  | panic (tag : String)
open Result

def order (a b : Int) := if a < b then (a,b) else (b,a)

def meeting (a b c : Int) :=
  let x := if a<b then a else b
  if x<a then value c else if x≠a then panic "meeting" else value b

def meetingrev (a b c : Int) :=
  let x := if a>b then a else b
  if x>a then value c else if a≠x then panic "meetingrev" else value b

def sorted (a b _c : Int) :=
  let (x,y) := order a b
  if x>y then panic "disorder" else pair x y

def three (a b c : Int) :=
  let (x,y) := if a<b then (a,b) else if a<c then (a,c) else (c,a)
  if x>y then panic "wrong" else pair x y

def low (a b c : Int) :=
  let p := if a<b then a else b
  let q := if p<c then p else c
  if q>a ∨ q>b ∨ q>c then panic "minimum" else value q

def high (a b c : Int) :=
  let p := if a>b then a else b
  let q := if p>c then p else c
  if q<a ∨ q<b ∨ q<c then panic "maximum" else value q

def clip (a b c : Int) :=
  if a>b then panic "limits"
  else
    let v := if c<a then a else if c>b then b else c
    if v<a ∨ v>b then panic "outside" else value v

def median (a b c : Int) :=
  let (x,y) := order a b
  let v := if c<x then x else if c>y then y else c
  if v<x then panic "below" else if v>y then panic "above" else value v

def axes (a b c : Int) :=
  let x := if a<b then a else b
  let y := if c>a then c else a
  if x>y then panic "axes" else pair x y

def identical (a b c : Int) :=
  let check := fun x y => if x≠y then panic "alias" else value x
  if a=b then check a b else if b=c then check b c else if a=c then check c a else value 0

def distinct (a b c : Int) :=
  let check := fun (x y : Int) =>
    if x=y then panic "false_tie" else if x≥y then panic "not_strict" else value 8
  if a<b then check a b else if b<a then check b a else if c≤a then value 7 else check a c

def unsafeCase (a b c : Int) :=
  let (x,y) := if a<b then (a,b) else if b<a then (b,a) else (a,c)
  if x>y then panic "inverted" else if x=y then panic "tied" else pair x y

def weak (a b _c : Int) :=
  let (x,y) := order a b
  if x≥y then panic "same" else value x

def onebad (a b c : Int) :=
  let (x,y) := if a<b then (a,b) else if a<c then (a,c) else (b,c)
  if x>y then panic "last" else pair x y

def oneweak (a b c : Int) :=
  let (x,y) := if a=b then (a,b) else if b=c then (b,c) else (a,c)
  if x≠y then panic "unequal" else value x

def outside (a b c : Int) :=
  let x := if a<b then a else b
  let y := if c>b then b else c
  if x>y then panic "not_bound" else value y

def logged (a b c : Int) :=
  let (x,item) := if a<b then (a,a) else (b,c)
  if x>b then panic "after" else recorded x item item

-- A live difference must be computed, including its signed overflow.
def guarded (a b lo hi : Int) : Result :=
  let (x,y) := order a b
  if x>y then panic "inverted"
  else if y-x<lo then panic "underflow"
  else if hi≤y-x then panic "overflow"
  else value (y-x)

theorem distance (a b lo hi : Int) (valid : lo≤0) :
    guarded a b lo hi =
      if a≥b then
        if lo≤a-b ∧ a-b<hi then value (a-b)
        else if hi≤a-b then panic "overflow" else panic "underflow"
      else
        if lo≤b-a ∧ b-a<hi then value (b-a)
        else if hi≤b-a then panic "overflow" else panic "underflow" := by
  simp only [guarded,order]
  repeat' first | rfl | omega | split

#print axioms distance
end Chosen
