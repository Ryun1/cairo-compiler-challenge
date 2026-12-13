namespace Monomial
open Resolve Checked.Signed

-- Distinct pairs have independent coordinates. Reject unsupported pairs
-- instead of falling back to a scalar abstraction or a hash key.
structure Quad where
  xy : Int
  xu : Int
  xv : Int
  yu : Int
  yv : Int
  uu : Int
  uv : Int
  k : Int
  deriving DecidableEq

def eval (t : Quad) (x y u v : Int) :=
  t.xy*(x*y)+t.xu*(x*u)+t.xv*(x*v)+t.yu*(y*u)+t.yv*(y*v)+t.uu*(u*u)+t.uv*(u*v)+t.k

def plus (a b : Quad) : Quad :=
  ⟨a.xy+b.xy,a.xu+b.xu,a.xv+b.xv,a.yu+b.yu,a.yv+b.yv,a.uu+b.uu,a.uv+b.uv,a.k+b.k⟩

def minus (a b : Quad) : Quad :=
  ⟨a.xy-b.xy,a.xu-b.xu,a.xv-b.xv,a.yu-b.yu,a.yv-b.yv,a.uu-b.uu,a.uv-b.uv,a.k-b.k⟩

def atom : Nat → Nat → Option Quad
  | 0,1 | 1,0 => some ⟨1,0,0,0,0,0,0,0⟩
  | 0,2 | 2,0 => some ⟨0,1,0,0,0,0,0,0⟩
  | 0,3 | 3,0 => some ⟨0,0,1,0,0,0,0,0⟩
  | 1,2 | 2,1 => some ⟨0,0,0,1,0,0,0,0⟩
  | 1,3 | 3,1 => some ⟨0,0,0,0,1,0,0,0⟩
  | 2,2 => some ⟨0,0,0,0,0,1,0,0⟩
  | 2,3 | 3,2 => some ⟨0,0,0,0,0,0,1,0⟩
  | _,_ => none

instance : Scalars Quad where
  constant n := ⟨0,0,0,0,0,0,0,n⟩
  asInt
    | ⟨0,0,0,0,0,0,0,n⟩ => some n
    | _ => none
  add := plus
  sub := minus
  product := atom

theorem exactAdd (a b : Quad) (x y u v : Int) :
    enc (enc (eval a x y u v) + enc (eval b x y u v)) = enc (eval (plus a b) x y u v) := by
  rw [forward]
  congr 1
  simp only [eval,plus,Int.add_mul]
  omega

theorem exactSub (a b : Quad) (x y u v z : Int) :
    (0 ≤ z ∧ z < P ∧ enc (eval a x y u v) = enc (z + enc (eval b x y u v))) ↔
      z = enc (eval (minus a b) x y u v) := by
  rw [backward]
  have e : eval a x y u v - eval b x y u v = eval (minus a b) x y u v := by
    simp only [eval,minus,Int.sub_mul]
    omega
  rw [e]

def argument (x y u v : Int) : Nat → Int
  | 0 => x
  | 1 => y
  | 2 => u
  | _ => v

theorem exactProduct (a : Quad) (i j : Nat) (x y u v : Int)
    (h : atom i j = some a) :
    enc (enc (argument x y u v i) * enc (argument x y u v j)) = enc (eval a x y u v) := by
  have eq : argument x y u v i * argument x y u v j = eval a x y u v := by
    unfold atom at h
    split at h <;> simp only [Option.some.injEq,reduceCtorEq] at h <;> try contradiction
    all_goals subst a; simp [argument,eval,Int.mul_comm]
  rw [← eq]
  exact (Int.mul_emod _ _ _).symm

open Cell
def start (flag : Option Int) (bits : List Bool) (withRC : Bool) : State Quad :=
  { fp := (if let some f := flag then [num f] else []) ++
      [factor 3,factor 2,factor 1,factor 0] ++ (if withRC then [rc 0] else []), bits:=bits }

-- Half-width signed products fit a tighter asymmetric range than the
-- symmetric envelope. Its positive limit is attained by MIN × MIN.
def fit (n a : Int) := -n≤a ∧ a<n
def bounds (n a : Int) := -(n*n)+n≤a ∧ a≤n*n

theorem rectangle (x y n : Int) (pos : 2≤n) (a : fit n x) (b : fit n y) :
    bounds n (x*y) := by
  let r : Signed.Range := ⟨-n,n-1⟩
  let out : Signed.Range := ⟨-(n*n)+n,n*n⟩
  have m := Int.mul_le_mul_of_nonneg_right pos (show 0≤n by omega)
  apply Signed.corners _ _ r r out
  · simp only [r,Signed.inside]; unfold fit at a; omega
  · simp only [r,Signed.inside]; unfold fit at b; omega
  · simp only [Signed.rectangle,r,out,Signed.inside,Int.neg_mul,Int.mul_neg,Int.neg_neg,
      Int.mul_sub,Int.sub_mul,Int.mul_one,Int.one_mul]
    omega

theorem envelopes (p q n h : Int) (hp : bounds n p) (hq : bounds n q)
    (pos : 1≤n) (width : h=2*(n*n)) :
    fit h p ∧ fit h q ∧ fit h (p-q) ∧ fit h (q-p) ∧ fit h (-q) ∧
    (-h≤p+q ∧ p+q≤h) ∧ (p+q=h ↔ p=n*n ∧ q=n*n) := by
  simp only [bounds,fit] at *
  omega

-- A successful sum may be undone. Cancelling cannot justify removing
-- the guard on the sum itself. Both the product and sum may be live.
theorem cancel (p q h : Int) (typed : fit h p) :
    (p-q+q=p ∧ fit h (p-q+q)) ∧
    (q+(p-q)=p ∧ fit h (q+(p-q))) ∧
    (q-(q-p)=p ∧ fit h (q-(q-p))) ∧
    (p+q-q=p ∧ fit h (p+q-q)) := by
  unfold fit at *
  omega

#print axioms exactAdd
#print axioms exactSub
#print axioms exactProduct
#print axioms rectangle
#print axioms envelopes
#print axioms cancel
end Monomial

namespace Monomial

-- The positive endpoint of a signed product only occurs at MIN × MIN.
theorem topLeft (x y n : Int) (pos : 2≤n) (a : fit n x) (b : fit n y)
    (top : x*y = n*n) : x = -n := by
  by_cases left : x = -n
  · exact left
  let l : Signed.Range := ⟨-n+1,n-1⟩
  let r : Signed.Range := ⟨-n,n-1⟩
  let out : Signed.Range := ⟨-(n*n),n*n-1⟩
  have m := Int.mul_le_mul_of_nonneg_right pos (show 0≤n by omega)
  have cert : Signed.rectangle l r out := by
    simp only [Signed.rectangle,l,r,out,Signed.inside,Int.neg_mul,Int.mul_neg,
      Int.mul_sub,Int.sub_mul,Int.add_mul,Int.mul_one,Int.one_mul]
    omega
  have bound := Signed.corners x y l r out
    (by simp only [l,Signed.inside]; unfold fit at a; omega)
    (by simp only [r,Signed.inside]; unfold fit at b; omega) cert
  simp only [Signed.inside,out] at bound
  omega

theorem top (x y n : Int) (pos : 2≤n) (a : fit n x) (b : fit n y) :
    x*y = n*n ↔ x = -n ∧ y = -n := by
  constructor
  · intro eq
    exact ⟨topLeft x y n pos a b eq,topLeft y x n pos b a ((Int.mul_comm y x).trans eq)⟩
  · rintro ⟨rfl,rfl⟩
    simp only [Int.neg_mul,Int.mul_neg,Int.neg_neg]

theorem dot (x y u v n h : Int) (pos : 2≤n) (width : h=2*(n*n))
    (a : fit n x) (b : fit n y) (c : fit n u) (d : fit n v) :
    ¬fit h (x*y+u*v) ↔ x = -n ∧ y = -n ∧ u = -n ∧ v = -n := by
  obtain ⟨_,_,_,_,_,edge,hit⟩ := envelopes _ _ _ _ (rectangle x y n pos a b)
    (rectangle u v n pos c d) (by omega) width
  rw [top x y n pos a b, top u v n pos c d] at hit
  unfold fit
  omega

-- Both dot products fail at exactly the same four-dimensional corner.
-- The successful first guard suffices even though these expressions differ.
theorem paired (x y u v n h : Int) (pos : 2≤n) (width : h=2*(n*n))
    (a : fit n x) (b : fit n y) (c : fit n u) (d : fit n v) :
    fit h (x*y+u*v) ↔ fit h (x*u+y*v) := by
  have left := dot x y u v n h pos width a b c d
  have right := dot x u y v n h pos width a c b d
  unfold fit at *
  omega

#print axioms top
#print axioms dot
#print axioms paired
end Monomial
