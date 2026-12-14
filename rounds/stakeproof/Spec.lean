import Stake

namespace Weight
open Dynamic Dynamic.Stake

local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123 + 17*2^64 : Nat)

structure Input where
  a : Nat
  b : Nat
  d : Nat
  e : Nat

-- All non-pointer expressions. A single failed widening can introduce
-- hi,lo on a path. A second pair cannot reuse these names.
inductive Term where
  | base | stake | baseTotal | stakeTotal | hi | lo
  | num (x : Nat)
  | add (x y : Term)
  | mul (x y : Term)
  | sub (x y : Term)
  | div (x y : Term)
  | rem (x y : Term)
  deriving DecidableEq

def Term.val (i : Input) (h l : Nat) : Term → Nat
  | .base => i.a
  | .stake => i.b
  | .baseTotal => i.d
  | .stakeTotal => i.e
  | .hi => h
  | .lo => l
  | .num n => n
  | .add x y => (x.val i h l + y.val i h l)%P
  | .mul x y => (x.val i h l * y.val i h l)%P
  | .sub x y => (x.val i h l + P - y.val i h l)%P
  | .div x y => x.val i h l / y.val i h l
  | .rem x y => x.val i h l % y.val i h l

inductive Answer where
  | ok (x : Nat)
  | panic (tag : Nat)
  deriving DecidableEq

def packet (s : String) := s.toList.foldl (fun x c => 256*x+c.toNat) 0

def report : Result → Answer
  | .ok n => .ok n
  | .zero => .panic (packet "Division by 0")
  | .unwrap => .panic (packet "Option::unwrap failed.")
  | .overflow => .panic (packet "u128_add Overflow")

-- Use a deterministic quotient/remainder expression only where the
-- independent all-witness theorem establishes both directions.
def Valid (p : Plan) (x d : Nat) : Prop :=
  0<d ∧ d≤R ∧ p.bound d ∧ p.cover x d ∧ x/d<R

theorem summarize (p : Plan) (x d : Nat) (ok : Valid p x d) :
    (∀ f s, raw p x d f s → s=expected p x d f ∧ allowed p (x/d) d f) ∧
    raw p x d (hint p (x/d)) (expected p x d (hint p (x/d))) := by
  obtain ⟨pos,width,small,cover,fit⟩ := ok
  constructor
  · intro f s eq
    rw [Dynamic.all _ _ _ _ _ pos width small,and_iff_right fit] at eq
    exact eq
  · exact (Dynamic.all _ _ _ _ _ pos width small).mpr
      ⟨rfl,fit,honest _ _ _ pos cover⟩

-- The first subtree always denotes the zero/fallthrough edge. The
-- selection is made on a private hint cell, or on a field expression.
inductive Script where
  | reject
  | ok (v : Term)
  | panic (tag : Nat)
  | test (v : Term) (zero nz : Script)
  | pick (le : Bool) (a b : Term) (zero nz : Script)
  | guess (v : Term) (body : Script)
  | check (v : Term) (body : Script)
  | eq (a b : Term) (body : Script)
  | divide (p : Plan) (x d : Term) (body : Script)
  deriving DecidableEq

def select (normal : Bool) (c fail pass : Prop) : Prop :=
  ((normal=true → ¬c) ∧ fail) ∨ ((normal=true → c) ∧ pass)

-- In arbitrary-hint mode an uncovered division permits *any* result.
-- In honest mode it permits *none*. Proving one unique result in both
-- modes therefore cannot silently discard an invalid precondition.
def gate (normal : Bool) (good body : Prop) : Prop :=
  (good ∧ body) ∨ (normal=false ∧ ¬good)

theorem gate_ok (normal : Bool) (good body : Prop) (proof : good) :
    gate normal good body ↔ body := by simp [gate,proof]

def Script.run (i : Input) (normal : Bool) (z : Answer) (h l : Nat) : Script → Prop
  | .reject => False
  | .ok v => z = .ok (v.val i h l)
  | .panic t => z = .panic t
  | .test v a b =>
    if v.val i h l=0 then a.run i normal z h l else b.run i normal z h l
  | .pick le a b fail pass =>
    select normal (if le then a.val i h l ≤ b.val i h l else a.val i h l < b.val i h l)
      (fail.run i normal z h l) (pass.run i normal z h l)
  | .guess v rest =>
    ∃ q r, (normal=true → q=v.val i h l/R ∧ r=v.val i h l%R) ∧ rest.run i normal z q r
  | .check v rest => v.val i h l<R ∧ rest.run i normal z h l
  | .eq a b rest => a.val i h l=b.val i h l ∧ rest.run i normal z h l
  | .divide p x d rest => gate normal (Valid p (x.val i h l) (d.val i h l))
      (rest.run i normal z h l)

def Script.builtin : Script → Nat
  | .reject | .ok _ | .panic _ => 0
  | .test _ a b | .pick _ _ _ a b => max a.builtin b.builtin
  | .guess _ k | .eq _ _ k => k.builtin
  | .check _ k => k.builtin+1
  | .divide p _ _ k => k.builtin + (if p=.small then 3 else 4)

-- An independently written specification of the symbolic control tree.
def failure (v : Term) : Script :=
  let emit := Script.test .hi .reject (.panic (packet "Option::unwrap failed."))
  .guess v (.check .hi (.check .lo
    (.eq v (.add (.mul .hi (.num R)) .lo)
      (.test (.add .hi (.num (P-H)))
        (.check (.add .lo (.num (R-1))) emit)
        (.check (.add .hi (.num (R-H))) emit)))))

def lower (x d : Term) (w : Nat) (k : Term → Script) : Script :=
  let extra := Term.mul (.rem x d) (.num w)
  let v := Term.add (.mul (.div x d) (.num w)) (.div extra d)
  .divide .small x d (.divide .small extra d
    (.pick false v (.num R) (failure v) (.check v (k v))))

def upper (x d : Term) (w : Nat) (k : Term → Script) : Script :=
  let v := Term.mul x (.num w)
  .divide (.quotient (cap w)) v d (k (.div v d))

def stage (x d : Term) (w : Nat) (k : Term → Script) : Script :=
  let large := Term.add d (.num (P-K))
  .pick true (.num R) large
    (.check large (upper x d w k))
    (.check (.add d (.num (R-K))) (lower x d w k))

def total (a b : Term) : Script :=
  let sum := Term.add a b
  .pick false sum (.num R)
    (.check (.sub sum (.num R)) (.panic (packet "u128_add Overflow")))
    (.check sum (.ok sum))

def spec : Script :=
  .test .baseTotal (.panic (packet "Division by 0")) (stage .base .baseTotal 7500000000 fun x =>
    .test .stakeTotal (total x (.num 0)) (stage .stake .stakeTotal 2500000000 (total x)))

#print axioms summarize
end Weight
