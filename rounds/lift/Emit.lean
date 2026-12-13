namespace Lift
open Checked
abbrev R := 2^128
abbrev W := 2^32

inductive Write where
  | add (x y : Arg)
  | mul (x y : Arg)
  | sub (x y : Arg)
  | store (x : Arg)

def push (s : String) := "[ap + 0] = " ++ s ++ ", ap++;"
def Write.render : Write → String
  | .add x y => push (x.render ++ " + " ++ y.render)
  | .mul x y => push (x.render ++ " * " ++ y.render)
  | .sub x y => x.render ++ " = [ap + 0] + " ++ y.render ++ ", ap++;"
  | .store x => push x.render

def Write.value (args stack : List Nat) : Write → Option Nat
  | .add x y => do return ((← x.read args stack) + (← y.read args stack)) % prime
  | .mul x y => do return ((← x.read args stack) * (← y.read args stack)) % prime
  | .sub x y => do return ((← x.read args stack) + prime - (← y.read args stack)) % prime
  | .store x => x.read args stack

def run (args stack : List Nat) : List Write → Option (List Nat)
  | [] => some (stack.take 3)
  | w::rest => do run args ((← w.value args stack) :: stack) rest

def render (code : List Write) := code.map Write.render ++ ["ret;"]

def mergeCode (yes no rest : List Write) :=
  ["jmp rel 6 if [fp + -3] != 0;"] ++ no.map Write.render ++ ["jmp rel 4;"] ++
    yes.map Write.render ++ render rest

def partialCode (code : List Write) :=
  code.map Write.render ++
  ["%{ memory[ap + 0] = " ++ toString R ++ " <= (memory[ap + -1] + -" ++ toString W ++ ") % PRIME %}",
   "jmp rel 7 if [ap + 0] != 0, ap++;",
   "[ap + -2] = [ap + 0] + " ++ toString W ++ ", ap++;",
   "[ap + -1] = [[fp + -5] + 0];", "jmp rel 11;",
   push ("[ap + -2] + " ++ toString (R-W)), "[ap + -1] = [[fp + -5] + 0];",
   push "[fp + -5] + 1",push "0",push "[ap + -5]","ret;",
   push "[fp + -5] + 1",push "1",push "0","ret;"]

-- The frame has two arguments and the range-check pointer at fp-5.
def divGroup (x : String) (d offset : Nat) : List String :=
  ["%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory" ++ x ++ ", " ++ toString d ++ ") %}",
   "[ap + 1] = [[fp + -5] + " ++ toString offset ++ "], ap++;",
   "[ap + 1] = [ap + 0] + " ++ toString (R-d) ++ ", ap++;",
   "[ap + 0] = [[fp + -5] + " ++ toString (offset+1) ++ "], ap++;",
   "[ap + -3] = [[fp + -5] + " ++ toString (offset+2) ++ "], ap++;",
   "[ap + -1] = [ap + -4] * " ++ toString d ++ ";",
   x ++ " = [ap + -1] + [ap + -3];"]

def residueCode (code : List Write) :=
  divGroup "[fp + -4]" (2^25) 0 ++ divGroup "[fp + -3]" 128 3 ++
  code.map Write.render ++ [push "[fp + -5] + 6", push "0",push "0",push "[ap + -4]","ret;"]

theorem residue (a b q r s t : Nat) (ha : a < W) (hb : b < 2^64) :
    Split.accepts a q r (2^25) ∧ Split.accepts b s t 128 ↔
    q = a / 2^25 ∧ r = a % 2^25 ∧ s = b / 128 ∧ t = b % 128 ∧ r+t*2^25 < W := by
  unfold W at *
  rw [Split.unique _ _ _ _ (by omega) (by decide) (by decide),
      Split.unique _ _ _ _ (by omega) (by decide) (by decide)]
  omega

theorem partialSum (x : Nat) (hx : x < R) (y : Option Nat) :
    Fusion.upper x W y ↔ y = if x < W then some x else none := by
  have hp : R < Fusion.P := by decide
  have e := Fusion.checked_sum (W-1) 0 [x] (by decide) (by decide) (by simpa using hx) y
  have h : x ≤ W-1 ↔ x < W := by unfold W; omega
  simpa only [List.sum_cons,List.sum_nil,Nat.zero_add,Nat.add_zero,Fusion.add,Nat.mod_eq_of_lt (Nat.lt_trans hx hp),h,show W-1+1=W by decide] using e

#print axioms residue
#print axioms partialSum
end Lift

namespace Lift
open Checked
def ret : List Write := [.store (.imm 0),.store (.imm 0),.store (.ap 2)]
def pack (k : Nat) : List Write := [.mul (.fp 0) (.imm k),.add (.fp 1) (.ap 0)]
def more (i : Nat) : List Write := [.mul (.ap 0) (.imm W),.add (.fp i) (.ap 0)]
def words := pack W ++ more 2 ++ more 3 ++ ret
def diff : List Write := [.add (.fp 1) (.imm 255),.sub (.ap 0) (.fp 0)] ++ ret
def product : List Write := [.mul (.fp 2) (.fp 1),.add (.ap 0) (.fp 0)] ++ ret
def yes : List Write := [.mul (.fp 2) (.imm 256)]
def no : List Write := [.add (.fp 1) (.imm 5)]
def tailOps : List Write := [.add (.ap 0) (.fp 2)] ++ ret
def join := mergeCode yes no tailOps
def combine : List Write := [.mul (.ap 2) (.imm (2^25)),.add (.ap 7) (.ap 0)]

macro "execute" : tactic => `(tactic|
  simp only [words,pack,more,diff,product,yes,no,tailOps,combine,ret,List.cons_append,
    List.nil_append,run,Write.value,Arg.read,List.getElem?_cons_zero,List.getElem?_cons_succ,
    Option.pure_def,Option.bind_eq_bind,Option.bind_some,List.take,Option.some.injEq,List.cons.injEq,and_true])

-- Common two-lane encoding and the wider partial conversion.
theorem pack_ok (a b k : Nat) (h : a+b*k < R) :
    run [b,a] [] (pack k ++ ret) = some [a+b*k,0,0] := by
  have hp : R < prime := by decide
  execute
  rw [Nat.mod_eq_of_lt (show b*k<prime by omega),Nat.mod_eq_of_lt (by omega)]

theorem partial_ok (a b : Nat) (ha : a<2^32) (hb : b<2^32) (y : Option Nat) :
    (∃ x t, run [b,a] [] (pack 17) = some [x,t] ∧ Fusion.upper x W y) ↔
      y = if a+b*17 < W then some (a+b*17) else none := by
  have h : a+b*17 < R := by unfold R; omega
  have hp : R < prime := by decide
  execute
  rw [Nat.mod_eq_of_lt (show b*17<prime by omega),Nat.mod_eq_of_lt (by omega)]
  simp [partialSum _ h]

theorem words_ok (a b c d : Nat) (ha : a<W) (hb : b<W) (hc : c<W) (hd : d<W) :
    run [d,c,b,a] [] words = some [a+(b+(c+d*W)*W)*W,0,0] ∧
    a+(b+(c+d*W)*W)*W < R := by
  have hp : 2^129 < prime := by decide
  execute
  unfold W R at *
  simp (disch := omega) only [Nat.mod_eq_of_lt]
  exact ⟨trivial,by omega⟩

theorem product_ok (a b c : Nat) (ha : a<W) (hb : b<W) (hc : c<W) :
    run [c,b,a] [] product = some [a*b+c,0,0] ∧ a*b+c < 2^64 := by
  have hp : 2^129 < prime := by decide
  have h := Nat.mul_le_mul (Nat.le_of_lt_succ ha) (Nat.le_of_lt_succ hb)
  execute
  unfold W at *
  rw [Nat.mod_eq_of_lt (show a*b<prime by omega), Nat.mod_eq_of_lt (by omega)]
  omega

theorem diff_ok (a b : Nat) (ha : a<256) (hb : b<256) :
    run [b,a] [] diff = some [a+255-b,0,0] ∧ a+255-b < 2^16 := by
  have hp : 2^129 < prime := by decide
  execute
  rw [Nat.mod_eq_of_lt (show a+255<prime by omega),reduceSub (by omega) (by omega)]
  omega

theorem merge_ok (a b : Nat) (ha : a<256) (hb : b<256) (flag : Bool) :
    let x := if flag then a*256 else b+5
    run [flag.toNat,b,a] [] ((if flag then yes else no) ++ tailOps) =
      some [x+a,0,0] ∧ x+a < 2^16 := by
  have hp : 2^129 < prime := by decide
  cases flag <;> simp only [Bool.false_eq_true,ite_false,ite_true] <;> execute
  all_goals
    simp (disch := omega) only [Nat.mod_eq_of_lt]
    exact ⟨trivial,by omega⟩

-- Newest cell first after two divmod groups. Do not assume anything
-- about the unused products, quotients, or biased range-check values.
theorem combine_ok (r t prod bias q prod' bias' q' : Nat) (hr : r<2^25) (ht : t<128) :
    run [] [prod,bias,t,q,prod',bias',r,q'] combine =
      some [r+t*2^25,t*2^25,prod] ∧ r+t*2^25 < W := by
  have hp : 2^129 < prime := by decide
  execute
  unfold W
  rw [Nat.mod_eq_of_lt (show t*2^25<prime by omega),Nat.mod_eq_of_lt (by omega)]
  omega

#print axioms pack_ok
#print axioms partial_ok
#print axioms words_ok
#print axioms product_ok
#print axioms diff_ok
#print axioms merge_ok
#print axioms combine_ok
end Lift
