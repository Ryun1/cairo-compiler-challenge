import Direct
import VaultMath
namespace Vault
open Settle
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)

def inputs := [Term.amount,.units,.total,.bps]
def outputs := [Term.gas,.low,.high,.length]

def parsed (image : Image) :=
  Direct.read image 77 outputs 80 (Direct.initial 1939 inputs)

structure Column where
  low : Term
  high : Term
  carry : Option Term
  count : Nat
  lim : Nat

namespace Column
def q (c : Column) := Term.div c.high (.num (c.count*K))
def t (c : Column) := Term.rem c.high (.num (c.count*K))
def z (c : Column) :=
  let v := Term.add c.low (.mul c.t (.num K))
  match c.carry with | none => v | some x => .add v x
def word (c : Column) := Term.rem c.z (.num R)
def next (c : Column) :=
  let n := if c.count=1 then c.q else Term.add c.q c.q
  Term.add n (.div c.z (.num R))
def wrap (c : Column) (n : Node) :=
  Node.fixed c.high (c.count*K)
    (.divide (.quotient (Mixed.cap c.count c.lim)) c.z (.num R) n)
end Column

def l (x y : Term) := Term.mul (.rem x (.num K)) y
def h (x y : Term) := Term.mul (.div x (.num K)) y

def first : Column := ⟨l .amount .total,h .amount .total,none,1,0⟩
def middle : Column := ⟨.add (l .amount .bps) (l .units .total),
  .add (h .amount .bps) (h .units .total),some first.next,2,R-2⟩
def last : Column := ⟨l .units .bps,h .units .bps,some middle.next,1,2*R-2⟩

def done (top : Term) : Node :=
  .check top (.eq first.word .gas (.eq middle.word .low
    (.eq last.word .high (.eq top .length (Direct.token 28)))))

def finish : Node :=
  .pick false last.next (.num R) (done (.sub last.next (.num R))) (done last.next)
def expected : Node :=
  .fixed .amount K (.fixed .units K (first.wrap (middle.wrap (last.wrap finish))))

def recognizes (image : Image) : Bool :=
  decide (parsed image=some (expected,image.expected))
end Vault
