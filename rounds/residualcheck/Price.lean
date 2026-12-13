namespace Price
open Resolve Checked.Signed

-- Interpret the three axes as the opening balance and the two products.
-- Only factor slots, never arbitrary scalar cells, are multiplicands.
structure Terms where
  coeff : Form
  deriving DecidableEq

def pair : Nat → Nat → Option Terms
  | 0,1 | 1,0 => some ⟨⟨0,1,0,0⟩⟩
  | 2,3 | 3,2 => some ⟨⟨0,0,1,0⟩⟩
  | _,_ => none

instance : Scalars Terms where
  constant n := ⟨⟨0,0,0,n⟩⟩
  asInt t := Scalars.asInt t.coeff
  add x y := ⟨plus x.coeff y.coeff⟩
  sub x y := ⟨minus x.coeff y.coeff⟩
  product := pair

theorem product (b x y u v : Int) (i j : Nat) (t : Terms) (eq : pair i j=some t) :
    enc (enc (Monomial.argument x y u v i) * enc (Monomial.argument x y u v j)) =
      enc (eval t.coeff b (x*y) (u*v)) := by
  have h : Monomial.argument x y u v i * Monomial.argument x y u v j =
      eval t.coeff b (x*y) (u*v) := by
    unfold pair at eq
    split at eq <;> simp only [Option.some.injEq,reduceCtorEq] at eq <;> try contradiction
    all_goals subst t; simp [Monomial.argument,eval,Int.mul_comm]
  rw [← h]
  exact (Int.mul_emod _ _ _).symm

theorem narrow (n h x y : Int) (wide : 2*n ≤ h)
    (s : Monomial.fit n x) (t : Monomial.fit n y) :
    Monomial.fit h (x-y) ∧ Monomial.fit h (y-x) ∧ Monomial.fit h (x+y) ∧
    Monomial.fit h (x+x) := by
  unfold Monomial.fit at *
  omega

theorem spread (n h x y u v : Int) (large : 2≤n) (wide : h=2*(n*n))
    (a : Monomial.fit n x) (b : Monomial.fit n y)
    (c : Monomial.fit n u) (d : Monomial.fit n v) :
    Monomial.fit h (x*y-u*v) := by
  have p := Monomial.rectangle _ _ _ large a b
  have q := Monomial.rectangle _ _ _ large c d
  unfold Monomial.bounds at *
  unfold Monomial.fit
  omega

-- With a subtraction in the second update, the same size argument
-- would be unsound. Legal inputs reach exactly the first bad value.
theorem exception (n h : Int) (large : 2≤n) (wide : h=2*(n*n)) :
    let t := (-n)*(-n)
    Monomial.fit n (-n) ∧ Monomial.fit h (0+t) ∧ Monomial.fit h (0-t) ∧
    (0+t)-(0-t)=h ∧ ¬Monomial.fit h ((0+t)-(0-t)) := by
  have lower : 2*n ≤ n*n := Int.mul_le_mul_of_nonneg_right large (by omega)
  simp only [Int.neg_mul_neg, Monomial.fit]
  omega

-- Negative control with a fourth independent argument. Using three
-- coordinates would inadvertently assume the two bases were equal.
structure Separate where
  form : Form
  d : Int
  deriving DecidableEq

def value (x : Separate) (a b c d : Int) := eval x.form a b c + x.d*d

instance : Scalars Separate where
  constant n := ⟨⟨0,0,0,n⟩,0⟩
  asInt x := if x.d=0 then Scalars.asInt x.form else none
  add x y := ⟨plus x.form y.form,x.d+y.d⟩
  sub x y := ⟨minus x.form y.form,x.d-y.d⟩
  product _ _ := none

theorem independent (s t : Separate) (x y z d : Int) :
    value (Scalars.add s t) x y z d = value s x y z d + value t x y z d ∧
    value (Scalars.sub s t) x y z d = value s x y z d - value t x y z d := by
  simp only [value, Scalars.add, Scalars.sub, plus, minus, eval, Int.add_mul, Int.sub_mul]
  omega

#print axioms independent
#print axioms product
#print axioms narrow
#print axioms spread
#print axioms exception
end Price
