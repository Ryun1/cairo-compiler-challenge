namespace Spread
open Checked.Signed Resolve Resolve.Cell Monomial

def first : Quad := ⟨1,0,0,0,0,0,-1,0⟩
def second : Quad := ⟨0,1,0,0,-1,0,0,0⟩
def last : Quad := ⟨1,0,0,0,0,0,0,0⟩

-- A zero tag and no RC pointer are part of the helper ABI.
def correct (body : Words) :=
  Resolve.run body 4 body.length body.length 20 0 (start none [] false) =
    some ⟨[num 0,lin first,lin second,lin last],[],[],none,none⟩

instance (body : Words) : Decidable (correct body) := by
  unfold correct
  infer_instance

-- The independent oracle simplifies the last component of the caller.
-- Prove every intermediate valid in the signed output width, including
-- the pair of products and their cancellation before the final add.
theorem arithmetic (x y u v n h : Int) (size : 2≤n) (wide : h=2*(n*n))
    (a : fit n x) (b : fit n y) (c : fit n u) (d : fit n v) :
    fit h (x*y) ∧ fit h (u*v) ∧ fit h (x*u) ∧ fit h (y*v) ∧
    fit h (x*y-u*v) ∧ fit h (x*u-y*v) ∧ fit h (x*y-u*v+u*v) ∧
    Monomial.eval first x y u v=x*y-u*v ∧ Monomial.eval second x y u v=x*u-y*v ∧
    Monomial.eval last x y u v=x*y-u*v+u*v := by
  obtain ⟨xy,uv,m,_⟩ := envelopes _ _ _ _ (rectangle x y n size a b)
    (rectangle u v n size c d) (by omega) wide
  obtain ⟨xu,yv,k,_⟩ := envelopes _ _ _ _ (rectangle x u n size a c)
    (rectangle y v n size b d) (by omega) wide
  refine ⟨xy,uv,xu,yv,m,k,(cancel _ _ _ xy).1.2,?_⟩
  simp [Monomial.eval,first,second,last] <;> omega

#print axioms arithmetic
end Spread
