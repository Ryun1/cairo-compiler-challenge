namespace Checked.Products
open Checked.Signed Checked.Join

theorem mul (f : Nat → Int) (x y : Term) :
    enc (field f x * field f y) = enc (math f x * math f y) := by
  rw [value,value]
  exact (Int.mul_emod _ _ _).symm

-- Signed narrowing accepts a much wider source than a checked add.
-- Even the general i64*i64 product fits this envelope. The second hint
-- tests the biased residue, unlike the signed add/sub overflow test.
theorem narrow (v h a b : Int) (width : 0 < h ∧ 4*h ≤ W)
    (wide : -W ≤ 2*v ∧ 2*v ≤ W) :
    Admitted v h a b ↔
      ((a ≠ 0 ↔ enc (v+h) < 2*h) ∧ (a = 0 → (b ≠ 0 ↔ enc (v+h) < W))) := by
  have scale : 0 < W ∧ 4*W < P := by decide
  have ok : Success v h ↔ -h ≤ v ∧ v < h := by
    unfold Success
    rw [small (v+h) (by omega),small (v+W-h) (by omega)]
    split <;> split <;> omega
  have low : Low v h ↔ v < -h := by
    unfold Low
    rw [small (v+W+h) (by omega)]
    split <;> omega
  have high : High v h ↔ h ≤ v := by
    unfold High
    rw [small (v-h) (by omega)]
    split <;> omega
  unfold Admitted
  rw [small (v+h) (by omega)]
  by_cases ha : a = 0
  · by_cases hb : b = 0
    · simp [ha,hb,low]
      split <;> omega
    · simp [ha,hb,high]
      split <;> omega
  · simp [ha,ok]
    split <;> omega

-- Each multiplication is replaced by a fresh symbolic index. The
-- ordered list of factors gives its exact defining equation. Repeated
-- uses and both the narrow and wide values can share the index.
abbrev Pairs := List (Term × Term)

def factors (word : Int) (args stk : Stack) (tail : Words) :
    Option (Term × Term × Words) := do
  let a := component word 65536
  let b := component word 4294967296
  if word = instr 18506 0 a b then return (← fp args a, ← fp args b, tail)
  else if word = instr 18504 0 a b then return (← ap stk a, ← fp args b, tail)
  else if word = instr 18502 0 a 1 then
    let v::rest := tail | none
    return (← fp args a, .imm v, rest)
  else if word = instr 18500 0 a 1 then
    let v::rest := tail | none
    return (← ap stk a, .imm v, rest)
  else none

inductive Mode where
  | plain | dot | pair | live
  deriving DecidableEq

-- Dot uses the three-input template plus one extra FP slot and the
-- signed addition failure labels. Live returns (sum, product), so swap
-- exactly the success-frame copies with their proper AP-relative indices.
def addLabels (w : Nat) (v : Int) :=
  let i := "i" ++ toString w
  if v = label (i ++ "_sub Underflow") then label (i ++ "_add Underflow")
  else if v = label (i ++ "_sub Overflow") then label (i ++ "_add Overflow")
  else v

def suffix (w : Nat) : Mode → Words
  | .plain => []
  | .pair => (escapes w true).drop 2
  | .dot => (Checked.Join.suffix w false).map (addLabels w)
  | .live =>
    let base := (escapes w true).drop 2
    base.take 26 ++ [copy (-14),copy (-16)] ++ base.drop 28

-- Reuse the branch evaluator's pure stack decoder and signed suffix.
-- Frames are read-only. Product definitions accumulate in reverse order.
def run (args : Stack) (width : Nat) (mode : Mode) :
    Nat → Words → Stack → Pairs → Option (Pairs × Exit)
  | 0, _, _, _ => none
  | _+1, [], _, _ => none
  | k+1, word::rest, stk, terms => do
    if word = ret then
      guard (mode = .plain ∧ rest.isEmpty)
      let y::x::tag::_ := stk | none
      return (terms.reverse,.direct tag x y)
    else if word = instr 2566 0 (-1) 1 then
      guard ((word::rest) == suffix width mode)
      let y::x::_ := stk | none
      return (terms.reverse,.checked width (mode != .dot) x y)
    else if word = lit then
      let i::tail := rest | none
      run args width mode k tail (.imm i :: stk) terms
    else if word = instr 263 (-1) (-1) 1 then
      let delta::tail := rest | none
      guard (delta ≥ 2)
      run args width mode k (tail.drop (delta-2).toNat) stk terms
    else if word = instr 519 (component word 1) (-1) 1 then
      let delta::tail := rest | none
      guard (delta ≥ 2)
      let .imm n ← fp args (component word 1) | none
      guard (n = 0 ∨ n = 1)
      let next := if n = 0 then tail else tail.drop (delta-2).toNat
      run args width mode k next stk terms
    else if let some (x,y,tail) := factors word args stk rest then
      let t := Term.arg (args.length + terms.length)
      run args width mode k tail (t::stk) ((x,y)::terms)
    else
      run args width mode k rest ((← store word args stk)::stk) terms

#print axioms mul
#print axioms narrow
end Checked.Products
