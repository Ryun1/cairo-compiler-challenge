-- After crestcheck/Segment. The operands are u8 and nonnegative constants.
-- Simulate each BoundedInt operation over integers, including its declared range.
namespace Subtotal
open Signed Billing

inductive Expr where
  | a | b | lit (v : Nat)
  | add (l r : Expr) | sub (l r : Expr) | scale (l : Expr) (n : Nat)

def coeffs : Expr → Form
  | .a => ⟨1,0,0⟩
  | .b => ⟨0,1,0⟩
  | .lit v => ⟨0,0,v⟩
  | .add l r => combine .add (coeffs l) (coeffs r)
  | .sub l r => combine .sub (coeffs l) (coeffs r)
  | .scale l n => let f := coeffs l; ⟨f.a*n,f.b*n,f.k*n⟩

def compute (x y : Amount) : Expr → Int
  | .a => x.val
  | .b => y.val
  | .lit n => n
  | .add l r => compute x y l + compute x y r
  | .sub l r => compute x y l - compute x y r
  | .scale l n => compute x y l * n

theorem linear (x y : Amount) (e : Expr) :
    compute x y e = eval (coeffs e) x y := by
  induction e with
  | scale l n ih =>
    rw [compute,ih]
    simp only [coeffs,eval,Int.add_mul,Int.mul_assoc,Int.mul_comm x.val (↑n:Int),
      Int.mul_comm y.val (↑n:Int)]
  | add l r il ir | sub l r il ir => rw [compute,il,ir,coeffs,aff]; rfl
  | _ => simp [compute,coeffs,eval]

def span : Expr → Range
  | .a | .b => ⟨0,255⟩
  | .lit n => ⟨n,n⟩
  | .add l r => ⟨(span l).lo+(span r).lo,(span l).hi+(span r).hi⟩
  | .sub l r => ⟨(span l).lo-(span r).hi,(span l).hi-(span r).lo⟩
  | .scale l n => ⟨(span l).lo*n,(span l).hi*n⟩

theorem range (x y : Amount) (e : Expr) : inside (span e) (compute x y e) := by
  induction e with
  | scale l n ih => exact ⟨Int.mul_le_mul_of_nonneg_right ih.1 (Int.natCast_nonneg n),
                              Int.mul_le_mul_of_nonneg_right ih.2 (Int.natCast_nonneg n)⟩
  | add l r il ir | sub l r il ir =>
    simp only [span,inside,compute] at *
    omega
  | a => exact x.property
  | b => exact y.property
  | lit n => exact ⟨Int.le_refl _,Int.le_refl _⟩

-- A predicate on every subexpression. A good final span alone would
-- overlook intermediate underflows or overlarge products.
def every (p : Expr → Bool) : Expr → Bool
  | .add l r => p (.add l r) && every p l && every p r
  | .sub l r => p (.sub l r) && every p l && every p r
  | .scale l n => p (.scale l n) && every p l && p (.lit n)
  | e => p e

def fits (limit : Int) (e : Expr) := decide (0 ≤ (span e).lo ∧ (span e).hi ≤ limit)
def safe (x y : Amount) (limit : Int) (e : Expr) :=
  decide (0 ≤ compute x y e ∧ compute x y e ≤ limit)

theorem allSafe (x y : Amount) (limit : Int) (e : Expr)
    (pass : every (fits limit) e = true) : every (safe x y limit) e = true := by
  have node (z : Expr) (h : fits limit z = true) : safe x y limit z = true := by
    have hz := range x y z
    simp only [fits,safe,inside,decide_eq_true_eq] at *
    omega
  induction e with
  | scale l n il =>
    simp only [every,Bool.and_eq_true] at *
    exact ⟨⟨node _ pass.1.1,il pass.1.2⟩,node _ pass.2⟩
  | add l r il ir | sub l r il ir =>
    simp only [every,Bool.and_eq_true] at *
    exact ⟨⟨node _ pass.1.1,il pass.1.2⟩,ir pass.2⟩
  | _ => exact node _ pass

-- Check the translated subtotal against the source movements and handler.
def Exact (op : Op) (limit : Int) (s t : Form) (xs : List Row) (e : Expr) :=
  ∀ (x y : Amount) (p : Int) (r : Range), inside r (p + eval s x y) →
    every (safe x y limit) e = true ∧
    run op (p + eval s x y) (compute x y e) = p + eval t x y ∧
    Crest.eval op r (p + eval s x y) (xs.map (motion x y)) =
      Crest.tag true (checked r (run op (p + eval s x y) (compute x y e)))

theorem check (op : Op) (limit : Int) (s t : Form) (xs : List Row) (e : Expr)
    (valid : Valid op limit s t xs)
    (transfer : combine op s (coeffs e) = t)
    (typed : every (fits limit) e = true) : Exact op limit s t xs e := by
  intro x y p r start
  have eq : run op (p + eval s x y) (compute x y e) = p + eval t x y := by
    rw [linear,←transfer,aff]
    cases op <;> simp [run,Int.add_assoc,Int.add_sub_assoc]
  exact ⟨allSafe x y limit e typed,eq,eq.symm ▸ (valid x y p r start).1⟩

#print axioms check
end Subtotal
