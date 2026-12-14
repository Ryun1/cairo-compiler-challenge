import Engine

namespace DigitImage
open Settle Dynamic
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123+17*2^64 : Nat)
local notation "C" => (2^96 : Nat)

-- A fresh high/low witness is only reachable on a terminal failure.
-- Either the early cast or final cast fails, never both.
def failure (v : Term) (used : Nat) : Node :=
  let absent := Node.emit false (.num 0) (.num 0) (.num 1) (used+3)
  let emit := Node.test .hi .reject absent
  .guess v (.check .hi (.check .lo
    (.eq v (.add (.mul .hi (.num R)) .lo)
      (.test (.add .hi (.num (P-H)))
        (.check (.add .lo (.num (R-1))) emit)
        (.check (.add .hi (.num (R-H))) emit)))))

def cast (v : Term) (used : Nat) (next : Node) : Node :=
  .pick false v (.num R) (failure v used) (.check v next)

def fragment := Term.mul (.rem .amount (.num K)) .units
def upper := Term.add (.mul (.div .amount (.num K)) .units) (.div fragment (.num K))
def lower := Term.rem fragment (.num K)
def second := Term.add (.mul (.rem upper .total) (.num K)) lower
def joined := Term.add (.mul (.div upper .total) (.num K)) (.div second .total)

def divide (plan : Plan) (used : Nat) : Node :=
  .divide plan upper .total (.divide plan second .total
    (cast joined used (.emit false (.num 0) joined (.num 0) (used+1))))

def expected : Node :=
  let bias := Term.add .total (.num (P-K))
  .test .total (.error (.num 0) divisionByZero 0)
    (.fixed .amount K (.fixed fragment K
      (.pick true (.num R) bias
        (.check bias (divide (.split C) 15))
        (.check (.add .total (.num (R-K))) (cast upper 7 (divide .small 14))))))

end DigitImage
