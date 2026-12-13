-- Concatenate after Checked.Signed, Resolve and MixedWord.
namespace Compare
open Checked.Signed Resolve Resolve.Cell

-- Signed and unsigned operands differ in interpretation, not in the
-- range of the mathematical difference -n < x-y < n.
theorem equality (x y base n : Int) (bound : 0<n ∧ n≤W)
    (left : base≤x ∧ x<base+n) (right : base≤y ∧ y<base+n) :
    (enc (x-y)=0 ↔ x=y) ∧
    ∀ flag, MixedWord.admitted true n (x-y) flag ↔ (flag≠0 ↔ y≤x) := by
  have size : 4*W < P := by decide
  constructor
  · rw [small _ (by omega)]
    split <;> omega
  · intro flag
    rw [MixedWord.exact _ _ _ _ bound (by simp; omega)]
    omega

#print axioms equality

-- A path is a sequence of comparison operands and branch outcomes.
-- Record iff the event consumes a hint. Equality is computed directly.
abbrev Event := Bool × Form × Bool

def future (w : Int) (s : State Form) : Option (Cell Form) := do
  let d := part w 1
  let a := part w 65536
  let b := part w 4294967296
  if w = instr 18473 d 1 b then sub (← fp s d) (← fp s b)
  else if w = instr 18474 1 a b then add (← fp s a) (← fp s b)
  else MixedWord.delayed w s

-- There are two exact TestLessThan templates in these programs.
-- A pending value at AP is compared before filling AP[-1], or the hint
-- compares the two frame arguments' sum and writes the flag at AP.
-- The Python binder checks all PCs, operands and thresholds.
def walk (words : Words) (width logSite payload : Nat) (sites : List (Nat × Bool)) :
    Nat → Nat → State Form → Option Form → List Event → Option (Outcome Form)
  | 0, _, _, _, _ => none
  | fuel+1, pc, s, ahead, events => do
    let w::tail := words.drop pc | none
    let d := part w 1
    let a := part w 65536
    let step := walk words width logSite payload sites fuel
    if w = instr 2566 d (-1) 1 then
      let t::_ := tail | none
      guard (2≤t ∧ (pc,ahead.isSome)∈sites)
      let (true,operand,bit)::more := events | none
      let (x,v) ← (match ahead with
        | some x => do
          guard (d = -1 ∧ s.stk.head? = some .hole)
          pure (x,lin x)
        | none => do
          guard (d=0)
          let .lin x ← add (← fp s (-5)) (← fp s (-4)) | none
          pure (x,hole))
      guard (x=operand)
      step (pc+(if bit then t.toNat else 2)) (put s v) none more
    else if let some x := ahead then
      guard (w = instr 18468 (-1) 0 1)
      let n::_ := tail | none
      let .hole::rest := s.stk | none
      let y ← add (lin x) (num n)
      step (pc+2) {s with stk:=lin x::y::rest} none events
    else if w = instr 518 d (-1) 1 then
      let t::_ := tail | none
      guard (2≤t)
      let .lin x ← ap s d | none
      if s.log.isSome then
        guard (d = -1 ∧ x = ⟨0,0,0,1⟩)
        step (pc+t.toNat) s none events
      else
        let (false,operand,bit)::more := events | none
        guard (x=operand)
        step (pc+(if bit then t.toNat else 2)) s none more
    else if w = ret ∨ w = instr 4356 0 1 1 then
      guard (events.isEmpty)
      Resolve.run words width logSite payload (fuel+1) pc s
    else if w = lit then
      let n::_ := tail | none
      step (pc+2) (put s (num n)) none events
    else if w = instr 1031 (-1) (-1) 1 then
      let n::_ := tail | none
      guard (0<n ∧ n≤128 ∧ pc≠payload)
      if pc=logSite then
        guard (n=1 ∧ s.logged=false)
        step (pc+2) (put {s with logged:=true} (.arr 0)) none events
      else step (pc+2) {s with stk:=List.replicate n.toNat .hole ++ s.stk} none events
    else if w = instr 16385 d a 0 then
      guard (s.logged=true ∧ s.log.isNone)
      let .arr 0 ← ap s a | none
      step (pc+1) {s with log:=some (← fp s d)} none events
    else if w = instr 18470 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← fp s a) (num n))) none events
    else if w = instr 18468 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← ap s a) (num n))) none events
    else if w = instr 18468 d 0 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← sub (← ap s d) (num n))) none events
    else if w = instr 263 (-1) (-1) 1 then
      let t::_ := tail | none
      guard (2≤t)
      step (pc+t.toNat) s none events
    else if let some (.lin x) := future w s then
      step (pc+1) (put s .hole) (some x) events
    else step (pc+1) (← store w s) none events

end Compare
