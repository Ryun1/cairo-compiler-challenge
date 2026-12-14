/- Closed symbolic replay of the seven retained endpoints. This evaluator
   only accepts the observed subset of Cairo instructions, integer affine
   terms over the previous value and the method argument, separate linear
   dictionary and range-check segments and one unconstrained branch bit.
   Missing operations, unknown cells and aliased writes fail closed. -/
namespace Replay

inductive Cell where
  | key
  | choice
  | value (old amount constant : Int)
  | dict (index : Int)
  | rc (index : Int)
  deriving DecidableEq, Repr

open Cell

def old := value 1 0 0
def amount := value 0 1 0

def add : Cell → Cell → Option Cell
  | value a b c, value x y z => some (value (a+x) (b+y) (c+z))
  | dict n, value 0 0 c => some (dict (n+c))
  | rc n, value 0 0 c => some (rc (n+c))
  | _, _ => none

def sub : Cell → Cell → Option Cell
  | value a b c, value x y z => some (value (a-x) (b-y) (c-z))
  | _, _ => none

structure State where
  pc : Nat := 0
  ap : Int := 0
  stack : List (Int × Cell) := []
  rows : Int := 0
  pending : Bool := false
  current : Cell := old
  check : Option Cell := none
  trim : Option Cell := none
  branched : Bool := false
  deriving Repr

def init (method : Nat) : State :=
  if method == 2 || method >= 5 then { stack := [(-4,dict 0),(-3,key)] } else
  if method < 2 then { stack := [(-5,dict 0),(-4,key),(-3,amount)] } else
    { stack := [(-6,rc 0),(-5,dict 0),(-4,key),(-3,amount)] }

def read (s : State) (n : Int) : Option Cell := s.stack.lookup n

def fresh (s : State) (n : Int) (v : Cell) : Option State := do
  guard (n ≥ 0 && (read s n).isNone)
  return { s with stack := (n,v) :: s.stack }

/- Solve the equality dst = left + right with exactly one unknown. -/
def affine (s : State) (dst left : Int) (right : Cell) : Option State := do
  match read s dst, read s left with
  | none, some l => fresh s dst (← add l right)
  | some d, none => fresh s left (← sub d right)
  | _, _ => none

/- The previous value at row i is fixed by the valid squash witness:
   the previous final value, or the prior dictionary state. Every row
   must first present the same key, then commit exactly once. -/
def indirect (s : State) (dst base off : Int) : Option State := do
  match ← read s base with
  | rc n =>
    guard (n+off == 0 && s.check.isNone)
    let x ← read s dst
    return { s with check := some x }
  | dict n =>
    match n + off - s.rows*3 with
    | 0 =>
      guard (!s.pending && read s dst == some key)
      return { s with pending := true }
    | 1 =>
      guard s.pending
      fresh s dst s.current
    | 2 =>
      guard s.pending
      let x ← read s dst
      return { s with pending := false, rows := s.rows+1, current := x }
    | _ => none
  | _ => none

structure Result where
  rows : Int
  finalValue : Cell
  returned : Cell
  check : Option Cell
  trim : Option Cell
  deriving DecidableEq, Repr

def finish (s : State) : Option Result := do
  guard (!s.pending && read s (s.ap-2) == some (dict (3*s.rows)))
  guard (s.branched == s.check.isSome && !(s.branched && s.trim.isSome))
  if s.branched then guard (read s (s.ap-3) == some (rc 1))
  return ⟨s.rows, s.current, ← read s (s.ap-1), s.check, s.trim⟩

def off (w : Nat) (shift : Nat) : Int := ((w / 2^shift % 65536 : Nat) : Int) - 32768

def run (code : List Nat) (takeJump : Bool) : Nat → State → Option Result
  | 0, _ => none
  | fuel+1, s => do
    let w ← code[s.pc]?
    let a := off w 0
    let b := off w 16
    let c := off w 32
    let f := w / 2^48
    let ap := s.ap
    let step : State → Nat → Nat → State := fun next size extra =>
      { next with ap := ap+extra, pc := s.pc+size }
    if f == 8331 then
      guard (a == -2 && b == -1 && c == -1)
      return ← finish s
    let next : State ← match f with
      | 263 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s (← code[s.pc+1]?) 0
      | 518 => do
        guard (!s.branched && s.trim.isNone && b == -1 && c == 1)
        let tested ← read s (ap+a)
        let delta ← code[s.pc+1]?
        pure <| step { s with trim := some tested } (if takeJump then delta else 2) 0
      | 2566 => do
        guard (!s.branched && b == -1 && c == 1)
        let delta ← code[s.pc+1]?
        let t ← fresh s (ap+a) choice
        pure <| step { t with branched := true } (if takeJump then delta else 2) 1
      | 1031 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s 2 (← code[s.pc+1]?)
      | 16386 | 16387 | 18434 => do
        let d := if f == 16387 then a else ap+a
        let t ← indirect s d b c
        pure <| step t 1 (if f == 18434 then 1 else 0)
      | 18438 => do
        guard (b == -1 && c == 1)
        let n ← code[s.pc+1]?
        pure <| step (← fresh s (ap+a) (value 0 0 n)) 2 1
      | 18442 | 18450 => do
        guard (b == -1)
        let x ← read s (if f == 18442 then c else ap+c)
        pure <| step (← fresh s (ap+a) x) 1 1
      | 18468 | 18470 => do
        guard (c == 1)
        let n ← code[s.pc+1]?
        let t ← affine s (ap+a) (if f == 18470 then b else ap+b) (value 0 0 n)
        pure <| step t 2 1
      | 18472 | 18480 => do
        let x ← read s (if f == 18472 then c else ap+c)
        pure <| step (← affine s (ap+a) (ap+b) x) 1 1
      | _ => none
    run code takeJump fuel next

def R : Int := 2^128
def U : Int := 2^64
def L : Int := 2^32
def P : Int := 2^251 + 17 * 2^192 + 1

/- A valid range-check fixes the direction, independently of the hint.
   The four expressions are exactly those expected by symbolic replay. -/
theorem addHit (x y : Int) (hx : 0 ≤ x ∧ x < U) (hy : 0 ≤ y ∧ y < U) :
    (x+y+R-U)%P < R ↔ x+y < U := by
  rw [Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold U at * <;> omega

theorem addMiss (x y : Int) (hx : 0 ≤ x ∧ x < U) (hy : 0 ≤ y ∧ y < U) :
    (x+y-U)%P < R ↔ U ≤ x+y := by
  by_cases h : x+y < U
  · rw [← Int.add_mul_emod_self_right _ 1 P, Int.one_mul, Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold U at * <;> omega
  · rw [Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold U at * <;> omega

theorem subHit (x y : Int) (hx : 0 ≤ x ∧ x < L) (hy : 0 ≤ y ∧ y < L) :
    (x-y)%P < R ↔ y ≤ x := by
  by_cases h : x < y
  · rw [← Int.add_mul_emod_self_right _ 1 P, Int.one_mul, Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold L at * <;> omega
  · rw [Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold L at * <;> omega

theorem subMiss (x y : Int) (hx : 0 ≤ x ∧ x < L) (hy : 0 ≤ y ∧ y < L) :
    (x-y+R)%P < R ↔ x < y := by
  rw [Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> (try unfold R at *) <;> unfold L at * <;> omega

theorem trimMax (x : Int) (hx : 0 ≤ x ∧ x < L) :
    (x-(L-1))%P = 0 ↔ x = L-1 := by
  by_cases h : x = L-1
  · simp [h]
  · rw [← Int.add_mul_emod_self_right _ 1 P, Int.one_mul, Int.emod_eq_of_lt]
    all_goals unfold L P at * <;> omega

theorem trimMin (x : Int) (hx : 0 ≤ x ∧ x < L) :
    x%P = 0 ↔ x = 0 := by
  rw [Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> unfold L at * <;> omega

theorem increment (x : Int) (hx : 0 ≤ x ∧ x < L) (h : x ≠ L-1) :
    0 ≤ x+1 ∧ x+1 < L := by omega

theorem decrement (x : Int) (hx : 0 ≤ x ∧ x < L) (h : x ≠ 0) :
    0 ≤ x-1 ∧ x-1 < L := by omega

#print axioms trimMax
#print axioms trimMin
#print axioms increment
#print axioms decrement
#print axioms addHit
#print axioms addMiss
#print axioms subHit
#print axioms subMiss
end Replay
