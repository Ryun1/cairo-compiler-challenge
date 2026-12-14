-- A call edge witnesses a concrete relative instruction at a PC owned
-- by its source function. This gives static reachability, not a proof
-- that a particular caller always executes this edge.
namespace Release
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)

structure Edge where
  origin : Nat
  length : Nat
  pc : Nat
  word : Nat
  offset : Nat
  target : Nat

def edge (fromPc : Nat) (e : Edge) : Bool :=
  decide (e.origin=fromPc ∧ e.origin≤e.pc ∧ e.pc+2≤e.origin+e.length ∧
          e.word=0x1104800180018000 ∧ e.offset<P ∧ (e.pc+e.offset)%P=e.target)

def route (dest : Nat) : Nat → List Edge → Bool
  | current,[] => current == dest
  | current,e::es => edge current e && route dest e.target es

-- Keep structural wrappers and tuple order. A record of one element
-- has its element's width, as distinct from the empty record.
inductive Shape where
  | rc | gas | felt | u128 | u32 | u16 | empty
  | array (elem : Shape)
  | snapshot (target : Shape)
  | pair (a b : Shape)
  | wrapper (v : Shape)
  | either (a b : Shape)
  deriving DecidableEq

def Shape.size : Shape → Nat
  | .rc | .gas | .felt | .u128 | .u32 | .u16 => 1
  | .empty => 0
  | .array _ => 2
  | .snapshot v | .wrapper v => v.size
  | .pair a b => a.size+b.size
  | .either a b => 1+max a.size b.size

def packet := Shape.wrapper (.pair .empty (.array .felt))
def account := Shape.wrapper (.pair .u128 .u128)
def line := Shape.wrapper (.pair .u128 (.pair .u32 (.pair .u128 .u16)))
def span := Shape.wrapper (.wrapper (.snapshot (.array line)))

def stakeArgs : List Shape :=
  [.rc,.wrapper (.pair .empty (.pair .empty (.pair .empty .empty))),
   .wrapper .u128,.wrapper .u128,.wrapper .u128,.wrapper .u128]

def stakeReturn : List Shape := [.rc,.either (.wrapper .u128) packet]

def billArgs : List Shape := [.rc,.gas,span,account]

def billReturn : List Shape :=
  [.rc,.gas,.either (.wrapper (.pair span (.pair account .empty))) packet]

structure Header where
  selector : Nat
  start : Nat
  hops : List Edge
  params : List Shape
  returns : List Shape

def frame (h : Header) (s dest : Nat) (a r : List Shape) (n m : Nat) : Bool :=
  decide (h.selector=s ∧ 0<h.hops.length ∧ h.params=a ∧ h.returns=r ∧
    (h.params.map Shape.size).sum=n ∧ (h.returns.map Shape.size).sum=m) &&
    route dest h.start h.hops

def stakers (h : Header) : Bool :=
  frame h 0x3f652de4754ee954fb62dba154be7e85175ada893720910e7594bc3a7245574
    69572 stakeArgs stakeReturn 5 4

def billing (h : Header) : Bool :=
  frame h 0x1482408710165f49db4f7b422428870c37d86b0624cd661b387e24aa64f0249
    980 billArgs billReturn 6 7

def retarget (h : Header) : Header :=
  { h with hops := h.hops.modify 0 (fun e => {e with offset := e.offset+1}) }

def retype (h : Header) : Header :=
  { h with params := h.params.modify 1 (fun _ => .u128) }

end Release
