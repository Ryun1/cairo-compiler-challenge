-- Append after Signed, Product, Relations and Linear.
namespace Products
open Signed
open Relations (Form Env eval merge)

inductive Atom where
  | value (x : Nat)
  | product (x y : Nat)

def canonical (x y : Nat) : Atom :=
  if x ≤ y then .product x y else .product y x

def interpret (v : Env) (keys : Nat → Atom) (i : Nat) : Int :=
  match keys i with
  | .value x => v x
  | .product x y => v x * v y

theorem factor (v : Env) (keys : Nat → Atom) (i x y : Nat)
    (eq : keys i = canonical x y) :
    interpret v keys i = v x * v y := by
  by_cases h : x ≤ y <;> simp [interpret,eq,canonical,h,Int.mul_comm]

-- One environment assigns each atom index its meaning. No assumptions
-- of independence or distinct arithmetic values are needed.
inductive HasForm (v : Env) (keys : Nat → Atom) : Form → Int → Prop where
  | input {i x : Nat} (id : keys i = .value x) : HasForm v keys [(i,1)] (v x)
  | product {i x y : Nat} {l r o : Range} {z : Int}
      (key : keys i = canonical x y)
      (hl : inside l (v x)) (hr : inside r (v y)) (rect : rectangle l r o)
      (width : subset o ⟨-(2^127),2^127-1⟩)
      (res : inside o z) (field : z%P = v x%P * (v y%P)%P) :
      HasForm v keys [(i,1)] z
  | widen {a x l t} (src : HasForm v keys a x)
      (typed : inside l x) (inc : subset l t) : HasForm v keys a x
  | success {a b x y z t op}
      (left : HasForm v keys a x) (right : HasForm v keys b y)
      (ok : checked t (run op x y) = .value z) :
      HasForm v keys (merge (Linear.scale op) a b) z
  | bounded {a b x y l r o t op}
      (left : HasForm v keys a x) (right : HasForm v keys b y)
      (hl : inside l x) (hr : inside r y) (cert : certificate op l r o t) :
      HasForm v keys (merge (Linear.scale op) a b) (run op x y)

theorem meaning {v keys a x} (derivation : HasForm v keys a x) :
    eval (interpret v keys) a = x := by
  induction derivation with
  | input id => simp [Relations.atom, interpret, id]
  | product key hl hr rect width res field =>
      rw [Relations.atom, factor _ _ _ _ _ key]
      have := corners _ _ _ _ _ hl hr rect
      simp only [inside,subset] at *
      rw [← Int.mul_emod] at field
      exact (unique _ _ (by omega) (by omega) field).symm
  | widen _ _ _ ih => exact ih
  | success _ _ ok ih1 ih2 =>
      rw [← ih1, ← ih2] at ok
      exact Linear.success _ _ _ _ _ _ ok
  | bounded _ _ hl hr cert ih1 ih2 =>
      have ok := (step _ _ _ _ _ _ _ cert hl hr).2
      rw [← ih1, ← ih2] at ok ⊢
      exact Linear.success _ _ _ _ _ _ ok

theorem substitute {v keys a b w x y z t op}
    (left : HasForm v keys a x) (right : HasForm v keys b y)
    (witness : HasForm v keys w z)
    (typed : inside t z) (eq : merge (Linear.scale op) a b = w) :
    checked t (run op x y) = .value z := by
  have h := Linear.reuse (interpret v keys) op a b w t eq (by rwa [meaning witness])
  rwa [meaning left, meaning right, meaning witness] at h

#print axioms Products.meaning
#print axioms Products.substitute
end Products
