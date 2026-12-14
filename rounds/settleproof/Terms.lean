import Walk
import Kernel

namespace Settle
open Checked.DivMod Dynamic
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123 + 17*2^64 : Nat)
local notation "D" => (10000 : Nat)
local notation "M" => (2^32 - 1 : Nat)

structure Line where
  amount : Nat
  units : Nat
  total : Nat
  bps : Nat
  deriving DecidableEq

def Line.valid (x : Line) := x.amount<R ∧ x.units≤M ∧ x.total<R ∧ x.bps<2^16

structure State where
  gas : Nat
  low : Nat
  high : Nat
  deriving DecidableEq

def State.valid (s : State) := s.gas+700<K ∧ s.low<R ∧ s.high<R

def State.balance (s : State) := s.high*R+s.low

structure Input where
  account : State
  words : Nat
  row : Line

-- The empty case uses an unused, zero-filled formal row. The interpreter
-- only exposes input cells on the edge proving span nonemptiness.
def empty : Line := ⟨0,0,0,0⟩

def input (s : State) (rows : List Line) : Input :=
  ⟨s,rows.length*4,rows.headD empty⟩

inductive Action where
  | stop (s : State)
  | fail (gas tag : Nat)
  | more (s : State)
  deriving DecidableEq

structure StepResult where
  exit : Action
  rc : Nat
  deriving DecidableEq

inductive Term where
  | gas | low | high | length | amount | units | total | bps
  | hi | lo
  | num (x : Nat)
  | add (x y : Term)
  | sub (x y : Term)
  | mul (x y : Term)
  | div (x y : Term)
  | rem (x y : Term)
  deriving DecidableEq

def sub (x y : Nat) := (x+P-y)%P

def Term.val (i : Input) (h l : Nat) : Term → Nat
  | .gas => i.account.gas
  | .low => i.account.low
  | .high => i.account.high
  | .length => i.words
  | .amount => i.row.amount
  | .units => i.row.units
  | .total => i.row.total
  | .bps => i.row.bps
  | .hi => h
  | .lo => l
  | .num n => n
  | .add x y => (x.val i h l+y.val i h l)%P
  | .sub x y => Settle.sub (x.val i h l) (y.val i h l)
  | .mul x y => (x.val i h l*y.val i h l)%P
  | .div x y => x.val i h l / y.val i h l
  | .rem x y => x.val i h l % y.val i h l

inductive Node where
  | reject
  | emit (again : Bool) (g a b : Term) (used : Nat)
  | error (g : Term) (tag used : Nat)
  | test (v : Term) (zero nz : Node)
  | pick (le : Bool) (a b : Term) (zero nz : Node)
  | guess (v : Term) (body : Node)
  | check (v : Term) (body : Node)
  | eq (a b : Term) (body : Node)
  | divide (p : Plan) (x d : Term) (body : Node)
  | fixed (x : Term) (d : Nat) (body : Node)
  deriving DecidableEq

-- Keep malformed numerical applications observable in both modes.
def Node.run (i : Input) (mode : Bool) (z : StepResult) (h l : Nat) : Node → Prop
  | .reject => False
  | .emit again g a b u =>
    let s := State.mk (g.val i h l) (a.val i h l) (b.val i h l)
    z=⟨if again then .more s else .stop s,u⟩
  | .error g t u => z=⟨.fail (g.val i h l) t,u⟩
  | .test v a b =>
    if v.val i h l=0 then a.run i mode z h l else b.run i mode z h l
  | .pick le a b fail pass =>
    Weight.select mode (if le then a.val i h l ≤ b.val i h l else a.val i h l < b.val i h l)
      (fail.run i mode z h l) (pass.run i mode z h l)
  | .guess v rest =>
    ∃ q r, (mode=true → q=v.val i h l/R ∧ r=v.val i h l%R) ∧ rest.run i mode z q r
  | .check v rest => v.val i h l<R ∧ rest.run i mode z h l
  | .eq a b rest => a.val i h l=b.val i h l ∧ rest.run i mode z h l
  | .divide p x d rest => Weight.gate mode (Weight.Valid p (x.val i h l) (d.val i h l))
      (rest.run i mode z h l)
  | .fixed x d rest => Weight.gate mode (x.val i h l/d<R) (rest.run i mode z h l)

def At (i : Input) (v : Term) (n : Nat) := ∀ h l, v.val i h l = n

def outOfGas := Weight.packet "Out of gas"
def divisionByZero := Weight.packet "Division by 0"
def chargeOverflow := Weight.packet "charge overflow"
def discountOverflow := Weight.packet "discount overflow"
def netUnderflow := Weight.packet "u128_sub Overflow"
def balanceUnderflow := Weight.packet "u256_sub Overflow"

def chargeCap := (R-1)*M/K+1

-- u128 subtraction on the amount after discount, followed by a u256
-- subtraction of that net value from the account.
def debit (g c discount : Term) (used : Nat) : Node :=
  let net := Term.sub c discount
  let residue := Term.sub .low net
  let borrowed := Term.add residue (.num R)
  .pick false net (.num R)
    (.check (.add net (.num R)) (.error g netUnderflow (used+1)))
    (.check net (.pick false residue (.num R)
      (.check borrowed (.test .high
        (.error g balanceUnderflow (used+2))
        (.emit true g borrowed (.sub .high (.num 1)) (used+2))))
      (.check residue (.emit true (.add g (.num 300)) residue .high (used+2)))))

def rebate (g c : Term) (used : Nat) : Node :=
  let product := Term.mul c .bps
  let left := Term.div product (.num (D*K))
  let right := Term.rem product (.num (D*K))
  let value := Term.add (.mul left (.num K)) (.div right (.num D))
  .fixed product (D*K)
    (.pick true (.num R) (.add left (.num (P-K)))
      (.check (.sub left (.num K)) (.error g discountOverflow (used+4)))
      (.check (.add left (.num (R-K))) (.fixed right D
        (debit g c value (used+7)))))

def wideFailure (g v : Term) : Node :=
  let emit := Node.test .hi .reject (.error g chargeOverflow 11)
  .guess v (.check .hi (.check .lo
    (.eq v (.add (.mul .hi (.num R)) .lo)
      (.test (.add .hi (.num (P-H)))
        (.check (.add .lo (.num (R-1))) emit)
        (.check (.add .hi (.num (R-H))) emit)))))

def lowCharge (g : Term) : Node :=
  let extra := Term.mul (.rem .amount .total) .units
  let v := Term.add (.mul (.div .amount .total) .units) (.div extra .total)
  .divide .small .amount .total (.divide .small extra .total
    (.pick false v (.num R) (wideFailure g v) (.check v (rebate g v 9))))

def highCharge (g : Term) : Node :=
  let v := Term.mul .amount .units
  .divide (.quotient chargeCap) v .total
    (rebate (.add g (.num 940)) (.div v .total) 6)

def charge (g : Term) : Node :=
  let large := Term.add .total (.num (P-K))
  .test .total (.error g divisionByZero 1)
    (.pick true (.num R) large
      (.check large (highCharge g))
      (.check (.add .total (.num (R-K))) (lowCharge g)))

def spec : Node :=
  let g := Term.sub .gas (.num 8360)
  .pick true (.num 8360) .gas
    (.check (.add .gas (.num (R-8360))) (.error .gas outOfGas 1))
    (.check g (.test .length
      (.emit false (.add g (.num 9060)) .low .high 1)
      (charge g)))

end Settle
