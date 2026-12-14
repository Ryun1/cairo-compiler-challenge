import Casts

namespace Ledger
open Checked.Reduction

abbrev Vec := List Int

def dot : Vec → List Nat → Int
  | [],_ => 0
  | _::_,[] => 0
  | a::cs,b::xs => a*b+dot cs xs

def one : Nat → Vec
  | 0 => [1]
  | i+1 => 0::one i

def add : Vec → Vec → Vec
  | [],ys => ys
  | xs,[] => xs
  | x::xs,y::ys => (x+y)::add xs ys

def scale (n : Int) (v : Vec) : Vec := v.map (n*·)

theorem basis (i : Nat) (xs : List Nat) :
    dot (one i) xs = ((xs[i]?.getD 0:Nat):Int) := by
  induction i generalizing xs with
  | zero => cases xs <;> simp [one,dot]
  | succ i ih => cases xs <;> simp [one,dot,ih]

theorem zero (a : Vec) : dot a []=0 := by cases a <;> rfl

theorem plus (a b : Vec) (xs : List Nat) :
    dot (add a b) xs = dot a xs + dot b xs := by
  induction a generalizing b xs with
  | nil => simp [add,dot]
  | cons x xs' ih =>
    cases b with
    | nil => simp [add,dot]
    | cons y ys =>
      cases xs with
      | nil => simp [zero]
      | cons => simp only [add,dot,ih,Int.add_mul]; omega

theorem times (n : Int) (a : Vec) (xs : List Nat) :
    dot (scale n a) xs = n*dot a xs := by
  unfold scale
  induction a generalizing xs with
  | nil => simp [dot]
  | cons x xs' ih =>
    cases xs with
    | nil => simp [zero]
    | cons => simp [dot,ih,Int.mul_add,Int.mul_assoc]

#print axioms plus
#print axioms times
end Ledger
