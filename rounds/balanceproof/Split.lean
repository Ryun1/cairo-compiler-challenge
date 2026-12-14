import Source

namespace Ledger
open Checked.Reduction

-- None means the common, operation-specific panic. The list is the
-- sequence of values required at consecutive RC segment addresses.
structure Reply where
  out : Option Nat
  cells : List Nat
  deriving DecidableEq

def failed (q r : Nat) : Reply :=
  ⟨none,[q,r,if q=A then r+(W-1) else q+(W-A)]⟩

def first (v : Nat) : Reply :=
  if v<W then ⟨some v,[v]⟩ else failed (v/W) (v%W)

-- This is a relation on untrusted comparison and division witnesses.
-- overflow includes reconstruction modulo P, q≠0, the two RCs and
-- the special ceiling-limb RC needed to exclude v+P.
inductive Split (v f : Nat) : Reply → Prop
  | narrow : f≠0 → v<W → Split v f ⟨some v,[v]⟩
  | wide : f=0 → overflow v q r → Split v f (failed q r)

theorem unique (v q r : Nat) (good : overflow v q r) : v/W=q ∧ v%W=r := by
  obtain ⟨_,_,hr,e⟩ := (overflow_spec ..).mp good
  apply (Nat.div_mod_unique (by decide : 0<W)).mpr
  rw [Nat.mul_comm] at e
  omega

theorem split (v f : Nat) (bound : v<P) (z : Reply) :
    Split v f z ↔ (f≠0 ↔ v<W) ∧ z=first v := by
  constructor
  · intro h
    cases h with
    | narrow flag lt => simp [flag,lt,first]
    | wide flag good =>
      have big := (overflow_iff _ bound).mp ⟨_,_,good⟩
      obtain ⟨hq,hr⟩ := unique _ _ _ good
      simp [flag,first,Nat.not_lt_of_le big,hq,hr]
  · rintro ⟨choice,rfl⟩
    unfold first
    split
    · exact .narrow (choice.mpr (by assumption)) (by assumption)
    · obtain ⟨q,r,good⟩ := (overflow_iff _ bound).mpr (by omega)
      obtain ⟨hq,hr⟩ := unique _ _ _ good
      rw [hq,hr]
      exact .wide (by omega) good

-- A source doubling beyond the 2^122 limit stays checked. Its failure
-- computes a fresh u with 2v=(u+W) mod P, then range-checks u.
def Post (twice : Bool) (v g : Nat) (z : Reply) :=
  if twice && decide (v<W) then
    (g≠0 ∧ (v+v)%P<W ∧ z=⟨some ((v+v)%P),[v,(v+v)%P]⟩) ∨
    (g=0 ∧ ∃ u, u<W ∧ (v+v)%P=(u+W)%P ∧ z=⟨none,[v,u]⟩)
  else z=first v

def response (twice : Bool) (v : Nat) : Reply :=
  if twice && decide (v<W) then
    if v+v<W then ⟨some (v+v),[v,v+v]⟩ else ⟨none,[v,v+v-W]⟩
  else first v

def accepts (twice : Bool) (v f g : Nat) :=
  (f≠0 ↔ v<W) ∧ ((twice=true ∧ v<W) → (g≠0 ↔ v+v<W))

theorem post (twice : Bool) (v g : Nat) (z : Reply) :
    Post twice v g z ↔
      (((twice=true ∧ v<W) → (g≠0 ↔ v+v<W)) ∧ z=response twice v) := by
  simp only [Post,response,Bool.and_eq_true,decide_eq_true_eq]
  by_cases live : twice=true ∧ v<W
  · have large : 2*W<P := by decide
    have small : v+v<P := by omega
    rw [ite_eq_left live,ite_eq_left live,Nat.mod_eq_of_lt small]
    by_cases fit : v+v<W
    · rw [ite_eq_left fit]
      constructor
      · rintro (⟨nz,_,rfl⟩|⟨_,u,hu,eq,_⟩)
        · exact ⟨by simp [fit,nz],rfl⟩
        · rw [Nat.mod_eq_of_lt (by omega)] at eq
          omega
      · rintro ⟨h,rfl⟩
        exact .inl ⟨(h live).mpr fit,fit,rfl⟩
    · rw [ite_eq_right fit]
      constructor
      · rintro (⟨_,bad,_⟩|⟨flag,u,hu,eq,rfl⟩)
        · contradiction
        · rw [Nat.mod_eq_of_lt (by omega)] at eq
          simp [eq,flag]
      · rintro ⟨h,rfl⟩
        have := h live
        exact .inr ⟨by omega,_,by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega,rfl⟩
  · simp [live]

def Run (ops : List Op) (twice : Bool) (xs : List Nat) (f g : Nat) (z : Reply) :=
  ∃ x r, Tape xs ops [] x ∧ Split x.toNat f r ∧
    if twice && r.out.isSome then Post true x.toNat g z else z=r

def field (s : Source) (xs : List Nat) := (norm (dot s.vec xs)).toNat

theorem behavior (ops : List Op) (s : Source) (matchCoeffs : coeffs ops []=s.vec)
    (twice : Bool) (xs : List Nat) (f g : Nat) (z : Reply) :
    Run ops twice xs f g z ↔
      accepts twice (field s xs) f g ∧ z=response twice (field s xs) := by
  have fit : field s xs<P := by
    unfold field
    have := canonical (dot s.vec xs)
    omega
  unfold Run
  simp only [arithmetic,matchCoeffs]
  generalize h : (norm (dot s.vec xs)).toNat = v
  unfold field at *
  rw [h] at fit
  simp only [h,split v f fit, and_assoc,exists_and_left,exists_eq_left,accepts]
  suffices rel : (if twice && (first v).out.isSome then Post true v g z else z=first v) ↔
      Post twice v g z by rw [rel,post]
  cases twice <;> by_cases small : v<W <;> simp [first,failed,Post,small]

def result (twice : Bool) (xs : List Nat) (s : Source) : Option Nat := do
  let v ← s.result xs
  if twice then fit (v+v) else some v

theorem visible (s : Source) (twice : Bool) (xs : List Nat)
    (typed : Typed xs) (valid : s.width≤2^122) :
    (response twice (field s xs)).out=result twice xs s := by
  unfold result
  rw [←precise xs s typed valid]
  change _ = (fit (field s xs)).bind _
  cases twice <;> by_cases small : field s xs<W <;>
    simp [response,fit,first,failed,small]
  split <;> rfl

#print axioms behavior
#print axioms visible
end Ledger
