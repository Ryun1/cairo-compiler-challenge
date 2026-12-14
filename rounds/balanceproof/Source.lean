import Tape

namespace Ledger
open Checked.Reduction

-- Direct specification for addition chains. twice preserves sharing
-- without expanding two copies of a large sub-expression.
inductive Sum where
  | arg (i : Nat)
  | plus (x y : Sum)
  | twice (x : Sum)

def Sum.vec : Sum → Vec
  | .arg i => one i
  | .plus x y => add x.vec y.vec
  | .twice x => scale 2 x.vec

def Sum.nodes : Sum → Nat
  | .arg _ => 1
  | .plus x y => x.nodes+y.nodes
  | .twice x => 2*x.nodes

def Sum.total (xs : List Nat) : Sum → Nat
  | .arg i => xs[i]?.getD 0
  | .plus x y => x.total xs+y.total xs
  | .twice x => 2*x.total xs

def fit (x : Nat) : Option Nat := if x<W then some x else none

def Sum.checked (xs : List Nat) : Sum → Option Nat
  | .arg i => fit (xs[i]?.getD 0)
  | .plus x y => do fit ((← x.checked xs)+(← y.checked xs))
  | .twice x => do
    let a ← x.checked xs
    fit (a+a)

theorem Sum.exact (xs : List Nat) (s : Sum) : s.checked xs=fit (s.total xs) := by
  induction s with
  | arg => rfl
  | plus x y a b =>
    simp only [checked,total,a,b,fit]
    by_cases hx : x.total xs<W
    · by_cases hy : y.total xs<W
      · simp only [hx,hy,ite_true]; rfl
      · simp [hx,hy,show ¬x.total xs+y.total xs<W by omega]
    · simp [hx,show ¬x.total xs+y.total xs<W by omega]
  | twice x a =>
    simp only [checked,total,a,fit,Nat.two_mul]
    by_cases hx : x.total xs<W
    · simp only [hx,ite_true]; rfl
    · simp [hx,show ¬x.total xs+x.total xs<W by omega]

theorem Sum.linear (xs : List Nat) (s : Sum) :
    dot s.vec xs = (s.total xs:Int) := by
  induction s with
  | arg => exact basis _ _
  | plus x y a b => simp [vec,total,Ledger.plus,a,b]
  | twice x a => simp [vec,total,times,a]

def Typed (xs : List Nat) := ∀ i : Nat,xs[i]?.getD 0<W

theorem Sum.bound (xs : List Nat) (s : Sum) (typed : Typed xs) :
    s.total xs≤s.nodes*W := by
  induction s with
  | arg i => simpa [nodes,total] using Nat.le_of_lt (typed i)
  | plus x y a b => rw [nodes,total,Nat.add_mul]; omega
  | twice x a => rw [nodes,total,Nat.mul_assoc]; omega

-- Source debits are ordered. A failure aborts the remaining sequence.
def pay (xs : List Nat) : List Nat → Nat → Option Nat
  | [],balance => some balance
  | i::is,balance =>
    let v := xs[i]?.getD 0
    if v≤balance then pay xs is (balance-v) else none

def charges : List Nat → Vec
  | [] => []
  | i::is => add (one i) (charges is)

def cost (xs : List Nat) (is : List Nat) :=
  (is.map (fun i : Nat => xs[i]?.getD 0)).sum

theorem pay_exact (xs is : List Nat) (b : Nat) :
    pay xs is b = if cost xs is≤b then some (b-cost xs is) else none := by
  unfold cost
  induction is generalizing b with
  | nil => simp [pay]
  | cons i is ih =>
    simp only [pay,List.map_cons,List.sum_cons,ih]
    repeat' split
    all_goals first | rfl | congr 1 <;> omega

theorem cost_linear (xs is : List Nat) : dot (charges is) xs = (cost xs is:Int) := by
  unfold cost
  induction is with
  | nil => simp [charges,dot]
  | cons i is ih => simp [charges,plus,basis,ih]

theorem cost_bound (xs is : List Nat) (typed : Typed xs) : cost xs is ≤ is.length*W := by
  unfold cost
  induction is with
  | nil => simp
  | cons i is ih =>
    have hi := typed i
    simp only [List.map_cons,List.sum_cons,List.length_cons,Nat.succ_mul]
    omega

inductive Source where
  | credit (s : Sum)
  | debit (fees : List Nat)

def Source.vec : Source → Vec
  | .credit s => s.vec
  | .debit is => add (one 0) (scale (-1) (charges is))

def Source.width : Source → Nat
  | .credit s => s.nodes
  | .debit is => is.length+1

def Source.result (xs : List Nat) : Source → Option Nat
  | .credit s => s.checked xs
  | .debit is => pay xs is (xs[0]?.getD 0)

theorem positive (x : Nat) (h : x≤2^250) : (norm x).toNat=x := by
  have large : 2^250 + W<P := by decide
  unfold norm
  rw [Int.emod_eq_of_lt (by omega) (by omega)]
  omega

theorem negative (x d : Nat) (h : x<d) (hd : d≤2^250) :
    W≤(norm ((x:Int)-(d:Int))).toNat := by
  have large : 2^250 + W<P := by decide
  unfold norm
  rw [← Int.add_mul_emod_self_right _ 1 (P:Int),Int.one_mul,Int.emod_eq_of_lt (by omega) (by omega)]
  omega

theorem precise (xs : List Nat) (s : Source) (typed : Typed xs) (valid : s.width≤2^122) :
    fit (norm (dot s.vec xs)).toNat = s.result xs := by
  cases s with
  | credit t =>
    rw [Source.width] at valid
    have limit := Nat.le_trans (t.bound xs typed) (Nat.mul_le_mul_right W valid)
    rw [Source.vec,Sum.linear,positive _ (by omega),Source.result,Sum.exact]
  | debit is =>
    rw [Source.width] at valid
    have h := Nat.le_trans (cost_bound xs is typed)
      (Nat.mul_le_mul_right W (show is.length≤2^122 by omega))
    have hx := typed 0
    have weak : W<2^250 := by decide
    rw [Source.vec,plus,times,Int.neg_one_mul,←Int.sub_eq_add_neg,basis,cost_linear,
        Source.result,pay_exact]
    by_cases ok : cost xs is ≤ xs[0]?.getD 0
    · rw [←Int.ofNat_sub ok, positive _ (by omega),ite_eq_left ok]
      exact ite_eq_left (by omega)
    · rw [ite_eq_right ok]
      exact ite_eq_right (Nat.not_lt_of_le (negative _ _ (Nat.lt_of_not_ge ok) (by omega)))

#print axioms precise
end Ledger
