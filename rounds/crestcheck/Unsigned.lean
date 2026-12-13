namespace MixedWord
open Checked.Signed Resolve Resolve.Cell

-- A narrow addition proves either z + W - n or z - n in one RC.
-- A subtraction proves either z or z + W. For n = W these also
-- describe the two full-width instructions.
def admitted (debit : Bool) (n z hint : Int) :=
  if hint ≠ 0 then enc (if debit then z else z+W-n) < W
  else enc (if debit then z+W else z-n) < W

theorem exact (debit : Bool) (n z hint : Int)
    (width : 0<n ∧ n≤W)
    (subtotal : if debit then -n<z ∧ z<n else 0≤z ∧ z<2*n) :
    admitted debit n z hint ↔ (hint ≠ 0 ↔ 0≤z ∧ z<n) := by
  have scale : 0<W ∧ 4*W<P := by decide
  cases debit <;> simp only [admitted, Bool.false_eq_true, ite_false, ite_true] at *
  · rw [small (z+W-n) (by omega),small (z-n) (by omega)]
    split <;> split <;> omega
  · rw [small z (by omega),small (z+W) (by omega)]
    split <;> split <;> omega

-- Compare the actual hint expression to the uniquely admissible branch.
theorem honest (debit : Bool) (n z : Int)
    (width : 0<n ∧ n≤W)
    (subtotal : if debit then -n<z ∧ z<n else 0≤z ∧ z<2*n) :
    admitted debit n z (if enc z<n then 1 else 0) := by
  have scale : 0<W ∧ 4*W<P := by decide
  rw [exact _ _ _ _ width subtotal,small z (by split at subtotal <;> omega)]
  split at subtotal <;> split <;> split <;> omega

#print axioms exact
#print axioms honest

-- Forward assignments to [ap+1] advance AP by one while leaving
-- a hole at the old AP. The next instruction must consume both
-- the pending value and the hole.
def delayed (w : Int) (s : State Form) : Option (Cell Form) := do
  let d := part w 1
  let a := part w 65536
  let b := part w 4294967296
  if w = instr 18482 1 a b then add (← fp s a) (← ap s b)
  else if w = instr 18480 1 a b then add (← ap s a) (← ap s b)
  else if w = instr 18472 d 1 b then sub (← ap s d) (← fp s b)
  else if w = instr 18481 d 1 b then sub (← fp s d) (← ap s b)
  else if w = instr 18480 d 1 b then sub (← ap s d) (← ap s b)
  else none

-- none means that the hint reads [ap] and writes [ap-1].
-- some (reg,k) means that it reads [reg+k]+[ap-1] and writes [ap].
abbrev Site := Nat × Option (Bool × Int)

def replay (words : Words) (payload : Nat) :
    Nat → Nat → State Form → Option Form → List Site → Option (Outcome Form)
  | 0, _, _, _, _ => none
  | fuel+1, pc, s, ahead, sites => do
    let w::tail := words.drop pc | none
    let d := part w 1
    let a := part w 65536
    let step := replay words payload fuel
    if w = instr 2566 d (-1) 1 then
      let t::_ := tail | none
      guard (2≤t)
      let bit::more := s.bits | none
      let (pos,operand)::remaining := sites | none
      guard (pc=pos)
      let (x,v) ← (match operand,ahead with
        | none,some x => do
          guard (d = -1 ∧ s.stk.head? = some .hole)
          pure (x,lin x)
        | some (reg,k),none => do
          guard (d=0)
          let y ← if reg then fp s k else ap s k
          let .lin x ← add y (← ap s (-1)) | none
          pure (x,hole)
        | _,_ => none)
      let probes := (pc,ahead.isSome,x)::s.probes
      step (pc+(if bit then t.toNat else 2)) (put {s with bits:=more,probes} v) none remaining
    else if let some x := ahead then
      guard (w = instr 18468 (-1) 0 1)
      let n::_ := tail | none
      let .hole::rest := s.stk | none
      let y ← add (lin x) (num n)
      step (pc+2) {s with stk:=lin x::y::rest} none sites
    else if w = ret ∨ w = instr 4356 0 1 1 then
      guard (sites.isEmpty && s.bits.isEmpty)
      Resolve.run words 4 words.length payload (fuel+1) pc s
    else if w = lit then
      let n::_ := tail | none
      step (pc+2) (put s (num n)) none sites
    else if w = instr 1031 (-1) (-1) 1 then
      let n::_ := tail | none
      guard (0<n ∧ n≤128 ∧ pc≠payload)
      step (pc+2) {s with stk:=List.replicate n.toNat .hole ++ s.stk} none sites
    else if w = instr 18470 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← fp s a) (num n))) none sites
    else if w = instr 18468 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← ap s a) (num n))) none sites
    else if w = instr 18468 d 0 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← sub (← ap s d) (num n))) none sites
    else if w = instr 263 (-1) (-1) 1 then
      let t::_ := tail | none
      guard (2≤t)
      step (pc+t.toNat) s none sites
    else if let some (.lin x) := delayed w s then
      step (pc+1) (put s .hole) (some x) sites
    else step (pc+1) (← store w s) none sites
end MixedWord
