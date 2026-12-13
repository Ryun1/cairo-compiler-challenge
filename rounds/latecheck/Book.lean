namespace Ledger
open Resolve Checked.Signed

-- Nine exact coordinates, in order: balance, four quantities,
-- and xy, xu, yv, uv. The products are not presumed independent
-- when establishing their ranges or relating them to arguments.
structure Book where
  value : Invoice.Affine
  deriving DecidableEq

def atom : Nat → Nat → Option Book
  | 0,1 | 1,0 => some ⟨⟨[0,0,0,0,0,1,0,0,0],0⟩⟩
  | 0,2 | 2,0 => some ⟨⟨[0,0,0,0,0,0,1,0,0],0⟩⟩
  | 1,3 | 3,1 => some ⟨⟨[0,0,0,0,0,0,0,1,0],0⟩⟩
  | 2,3 | 3,2 => some ⟨⟨[0,0,0,0,0,0,0,0,1],0⟩⟩
  | _,_ => none

instance : Scalars Book where
  constant k := ⟨Scalars.constant k⟩
  asInt t := Scalars.asInt t.value
  add a b := ⟨Scalars.add a.value b.value⟩
  sub a b := ⟨Scalars.sub a.value b.value⟩
  product := atom

def columns (b r s t q x y u v : Int) := [b,r,s,t,q,x*y,x*u,y*v,u*v]

def eval (price : Book) (b r s t q x y u v : Int) :=
  Invoice.value (columns b r s t q x y u v) price.value

theorem arithmetic (a c : Book) (b r s t q x y u v : Int) :
    eval (Scalars.add a c) b r s t q x y u v =
      eval a b r s t q x y u v + eval c b r s t q x y u v ∧
    eval (Scalars.sub a c) b r s t q x y u v =
      eval a b r s t q x y u v - eval c b r s t q x y u v :=
  Invoice.equations _ _ _

theorem product (p : Book) (i j : Nat) (b r s t q x y u v : Int)
    (h : atom i j=some p) :
    enc (enc (Monomial.argument x y u v i) * enc (Monomial.argument x y u v j))
      = enc (eval p b r s t q x y u v) := by
  have eq : Monomial.argument x y u v i * Monomial.argument x y u v j =
      eval p b r s t q x y u v := by
    unfold atom at h
    split at h <;> simp only [Option.some.injEq,reduceCtorEq] at h <;> try contradiction
    all_goals subst p; simp [Monomial.argument,eval,columns,Invoice.value,Invoice.dot,Int.mul_comm]
  rw [← eq]
  exact (Int.mul_emod _ _ _).symm

-- Two regions sum unsigned payments before using signed checks.
-- The sole check must agree with the first possibly failing prefix.
theorem sequence (b r s t q h m : Int) (size : 4*m<h)
    (start : -h≤b ∧ b<h) (hr : 0≤r ∧ r≤m) (hs : 0≤s ∧ s≤m)
    (ht : 0≤t ∧ t≤m) (hq : 0≤q ∧ q≤m) :
    Drift.check .add (Invoice.shape h) b [r,s,t,q] =
      Signed.checked (Invoice.shape h) (b+r+s+t+q) ∧
    Drift.check .add (Invoice.shape h) b [s,t] =
      Signed.checked (Invoice.shape h) (b+s+t) ∧
    (-2*h≤b+r+s+t+q ∧ b+r+s+t+q<2*h) ∧
    (-2*h≤b+s+t ∧ b+s+t<2*h) := by
  have base : Signed.inside (Invoice.shape h) b := by simp [Signed.inside,Invoice.shape]; omega
  have all : ∀ k ∈ [r,s,t,q], 0≤k := by intro k hk; simp at hk; omega
  have two : ∀ k ∈ [s,t], 0≤k := by intro k hk; simp at hk; omega
  rw [Drift.spine .add _ b _ base all, Drift.spine .add _ b _ base two]
  simp [Signed.run,Int.add_assoc]
  omega

#print axioms arithmetic
#print axioms product
#print axioms sequence
end Ledger
