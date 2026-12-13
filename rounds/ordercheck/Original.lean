namespace Original

-- Preserve an observable method result and the successful local log.
inductive Answer where
  | one (x : Int)
  | two (x tag : Int)
  | logged (x : Int)
  | panic (message : String)

open Answer

def window (a b c : Int) :=
  if a ≥ b then panic "open" else if b > c then panic "close"
  else if a ≥ c then panic "cross" else one 4

def weak (a b c : Int) :=
  if a > b then one 1 else if b > c then one 2 else if c < a then one 3
  else if c=a then one 4 else one 5

def strict (a b c : Int) :=
  if a > b then one 1 else if b ≥ c then one 2 else if a=c then one 3 else one 4

def reverse (a b c : Int) :=
  if a < b then one 1 else if b < c then one 2 else if a < c then one 3 else one 4

def ties (a b c : Int) :=
  if a < b then one 1 else if a > b then one 2 else if b ≠ a then panic "tie" else one c

def alias (a b c : Int) :=
  if a ≠ b then one 1 else if b ≥ c then one 2 else if c ≤ a then one 3 else one 4

def alias2 (a b c : Int) :=
  if b ≠ a then one 1 else if c ≠ b then one 2 else if a ≠ c then one 3 else one 4

def post (a b c : Int) :=
  if a ≥ b then panic "logged" else if b > c then panic "denied"
  else if c ≤ a then panic "impossible" else logged a

def same (a b c : Int) :=
  let snapshot := a
  if snapshot ≠ a then panic "alias" else if a < b then one b else one c

def fork (a b c : Int) :=
  if a ≥ b then
    if b < c then one 1 else if a < c then one 2 else one 3
  else
    if c ≤ b then one 4 else if c ≤ a then one 5 else one 6

def plus (a b _c n : Int) :=
  if a+b ≥ n then
    let d := a+b-n
    if d ≥ a then panic "sum_a" else if d ≥ b then panic "sum_b" else two d 1
  else
    let d := a+b
    if d < a then panic "low_a" else if d < b then panic "low_b" else two d 2

def minus (a b _c n : Int) :=
  if a < b then
    let d := a-b+n
    if a ≥ d then panic "borrow" else two d 1
  else
    let d := a-b
    if d > a then panic "debit" else two d 2

def carry (a b c n : Int) :=
  if a+b ≥ n then
    if a>c then one 1 else if a+b-n ≥ c then one 2 else one 3
  else
    if a<c then one 4 else if a+b<c then one 5 else one 6

def borrow (a b c n : Int) :=
  if a<b then
    if a<c then one 1 else if a-b+n ≤ c then one 2 else one 3
  else
    if a>c then one 4 else if a-b>c then one 5 else one 6

end Original
