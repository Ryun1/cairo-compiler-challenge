import Shape

namespace Ledger
open Checked.Reduction

-- A shared first pair can remain as an ordinary checked addition.
-- At the start of the fused tape AP[-1] holds its successful result.
def opening (xs : List Nat) := xs[0]?.getD 0 + xs[1]?.getD 0

def includeFirst (x : Nat) (r : Reply) : Reply := ⟨r.out,x::r.cells⟩

def guarded (xs : List Nat) (ops : List Op) (f g : Nat) (z : Reply) :=
  let p := opening xs % P
  (f=0 ∧ ∃ u, u<W ∧ p=(u+W)%P ∧ z=⟨none,[u]⟩) ∨
  (f≠0 ∧ p<W ∧ ∃ y r, Tape xs ops [p] y ∧ Split y.toNat g r ∧ z=includeFirst p r)

def joined (xs : List Nat) (s : Sum) :=
  if opening xs<W then includeFirst (opening xs) (first (field (.credit s) xs))
  else ⟨none,[opening xs-W]⟩

def front := add (one 0) (one 1)

theorem mirrorFirst (xs : List Nat) (small : opening xs<P) :
    Mirror xs [opening xs] [front] := by
  intro i
  cases i with
  | zero =>
    change (opening xs:Int) = norm (dot front xs)
    unfold front norm opening
    rw [plus,basis,basis,←Int.natCast_add,Int.emod_eq_of_lt (by omega) (by exact_mod_cast small)]
  | succ => simp [norm,dot]

def allowed (xs : List Nat) (s : Sum) (f g : Nat) : Prop :=
  (f≠0 ↔ opening xs<W) ∧
  (opening xs<W → (g≠0 ↔ field (.credit s) xs<W))

theorem guarded_behavior (xs : List Nat) (typed : Typed xs) (ops : List Op)
    (s : Sum) (eq : coeffs ops [front]=s.vec) (f g : Nat) (z : Reply) :
    guarded xs ops f g z ↔ allowed xs s f g ∧ z=joined xs s := by
  have big : 2*W<P := by decide
  have width : opening xs < 2*W := by
    have x := typed 0
    have y := typed 1
    unfold opening
    omega
  have enough : opening xs<P := by omega
  have last : field (.credit s) xs<P := by
    unfold field
    have := canonical (dot (Source.credit s).vec xs)
    omega
  have right : (∃ y r, Tape xs ops [opening xs] y ∧ Split y.toNat g r ∧
      z=includeFirst (opening xs) r) ↔
      (g≠0 ↔ field (.credit s) xs<W) ∧
      z=includeFirst (opening xs) (first (field (.credit s) xs)) := by
    simp only [exactTape _ _ _ _ (mirrorFirst xs enough),eq]
    change (∃ y r, y=norm (dot s.vec xs) ∧ Split y.toNat g r ∧
      z=includeFirst (opening xs) r) ↔ _
    rw [exists_comm]
    simp only [exists_eq_left]
    change (∃ r, Split (field (.credit s) xs) g r ∧ z=includeFirst (opening xs) r) ↔ _
    simp only [Ledger.split _ _ last,and_assoc,exists_and_left,exists_eq_left]
  unfold guarded joined allowed
  rw [Nat.mod_eq_of_lt enough]
  dsimp only
  rw [right]
  by_cases ok : opening xs<W
  · rw [ite_eq_left ok]
    constructor
    · rintro (⟨_,u,h,e,_⟩|⟨nonzero,_,choice,rfl⟩)
      · rw [Nat.mod_eq_of_lt (by omega)] at e
        omega
      exact ⟨⟨by simp [ok,nonzero],fun _ => choice⟩,rfl⟩
    · rintro ⟨⟨h,k⟩,rfl⟩
      exact .inr ⟨h.mpr ok,ok,k ok,rfl⟩
  · rw [ite_eq_right ok]
    constructor
    · rintro (⟨zero,u,h,e,rfl⟩|⟨_,bad,_⟩)
      · rw [Nat.mod_eq_of_lt (by omega)] at e
        simp [e,zero]; omega
      · contradiction
    · rintro ⟨⟨h,_⟩,rfl⟩
      exact .inl ⟨by omega,_,by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega,rfl⟩

theorem joined_visible (xs : List Nat) (typed : Typed xs) (s : Sum) (size : s.nodes≤2^122)
    (common : opening xs≤s.total xs) : (joined xs s).out=s.checked xs := by
  unfold joined
  split
  · exact visible (.credit s) false xs typed size |>.trans (by simp [result,Source.result])
  · rw [Sum.exact,fit,ite_eq_right (by omega)]

#print axioms guarded_behavior
#print axioms joined_visible
end Ledger
