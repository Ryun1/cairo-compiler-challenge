namespace Meet
open Chosen.Result

def nestedlow (a b c : Int) :=
  let x := if a<b then a else b
  let z := if x<c then x else c
  if z<a then value c else if a≠z then panic "lower" else value b

def nestedhigh (a b c : Int) :=
  let x := if a>b then a else b
  let z := if x>c then x else c
  if z>a then value c else if z≠a then panic "upper" else value b

def priority (a b c : Int) :=
  if c<a then panic "auth" else
  let x := if a<b then a else b
  if x<a then panic "limit"
  else if x≠a then panic "impossible"
  else if c=x then panic "plateau"
  else value b

def pairlow (a b c : Int) :=
  let (x,y) := if a<b then (a,b) else (b,a)
  if x<a then pair c y
  else if x≠a then panic "wrong"
  else if x=y then panic "equal"
  else pair x y

def pairhigh (a b c : Int) :=
  let (x,y) := if a<b then (a,b) else (b,a)
  if y>a then pair x c
  else if a≠y then panic "wrong"
  else if x=y then panic "equal"
  else pair y x

def reverseweak (a b c : Int) :=
  let x := if a<b then a else b
  if x<b then value a else if x=b then value c else panic "not_b"

def joint (a b c : Int) :=
  let x := if a<b then a else b
  if x<c then value c else if c<a then value b
  else if x≠a then panic "chain" else value a

def reversed (a b c : Int) :=
  let x := if a>b then a else b
  if x>c then value c else if c>a then value b
  else if a≠x then panic "chain" else value a

def weaklow (a b c : Int) :=
  let x := if a<b then a else b
  if x<a then panic "before" else if b=x then panic "tie" else value c

def weakhigh (a b c : Int) :=
  let x := if a>b then a else b
  if x>a then panic "before" else if x=b then panic "tie" else value c

def lostlow (a b c : Int) :=
  let x := if a<b then a else if a>c then b else c
  if x<a then panic "before" else if x≠a then panic "after" else value b

def losthigh (a b c : Int) :=
  let x := if a>b then a else if a<c then b else c
  if x>a then panic "before" else if a≠x then panic "after" else value b

def unrelated (a b c : Int) :=
  let x := if a>b then a else b
  if x>c then panic "outside" else if x≠a then panic "different" else value b

def limit (a b c : Int) :=
  let x := if a<b then a else b
  if x<c then panic "outside" else if a≠x then panic "different" else value b

end Meet
