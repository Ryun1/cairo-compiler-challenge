namespace Callers
open Checked.Signed Endpoint

-- Wider signed inputs with a large fixed offset can also have exactly
-- one exceptional value. Both ends use the same positive literal.
theorem offset (x n h : Int) (width : 2≤n ∧ n≤h) (typed : -n≤x ∧ x<n) :
    Endpoint.One true h (x+(h-n+1)) ∧ Endpoint.One false h (x-(h-n+1)) := by
  simp [Endpoint.One]
  omega

-- The arithmetic result in the wrapping API is signed modulo 2*h.
-- The caller observes an overflow bit as well as both extremal values.
def api (p : Int × Int) : Int × Bool := (p.2, decide (p.1≠0))

theorem wrappedAPI (upper : Bool) (z h a b : Int) (width : 0<h ∧ 2*h≤W)
    (ok : Endpoint.One upper h z) (valid : Admitted z h a b) :
    api (regular h z a b) = api (trim upper h z) ∧
    api (trim upper h z) = (enc ((z+h)%(2*h)-h),decide (z < -h ∨ h≤z)) := by
  rw [wrapped _ _ _ _ _ width ok valid]
  simp only [api, trim, test _ _ _ width ok]
  by_cases edge : z=boundary upper h
  · subst z
    cases upper
    · have eq : (-h-1+h)%(2*h) = 2*h-1 := by
        rw [show -h-1+h = (2*h-1)-2*h by omega, Int.sub_emod,Int.emod_self,Int.sub_zero,Int.emod_emod]
        exact Int.emod_eq_of_lt (by omega) (by omega)
      simp [boundary,eq,show 2*h-1-h=h-1 by omega]
      omega
    · rw [show boundary true h = h by rfl]
      rw [show h+h=2*h by omega, Int.emod_self]
      simp
  · have safe : -h≤z ∧ z<h := by
      cases upper <;> simp [Endpoint.One,boundary] at * <;> omega
    rw [ite_eq_right edge, Int.emod_eq_of_lt (by omega) (by omega)]
    simp [show z+h-h=z by omega,show ¬z < -h by omega,show ¬h≤z by omega]

-- Failure of the first addition survives subsequent cancellation, even
-- though the final expression would simplify to the first product.
theorem restore (x y u v n h : Int) (pos : 2≤n) (width : h=2*(n*n))
    (a : Monomial.fit n x) (b : Monomial.fit n y)
    (c : Monomial.fit n u) (d : Monomial.fit n v) :
    Endpoint.One true h (x*y+u*v) ∧ Monomial.fit h (x*y+u*v-u*v) ∧ (x*y+u*v-u*v=x*y) := by
  have exact := Monomial.rectangle _ _ _ pos a b
  have lower : 2*n ≤ n*n := Int.mul_le_mul_of_nonneg_right pos (by omega)
  refine ⟨dot _ _ _ _ _ _ pos width a b c d,?_,by omega⟩
  unfold Monomial.bounds at exact
  unfold Monomial.fit
  omega

-- Relate the exact probe and zero-test operands recovered from both
-- images to one typed source expression.
def Corresponds (upper : Bool) (h source probe guard : Int) :=
  probe=source ∧
  (enc guard=0 ↔ source=boundary upper h) ∧
  ∀ a b, Admitted probe h a b →
    regular h probe a b=trim upper h source ∧
    api (regular h probe a b) =
      (enc ((source+h)%(2*h)-h),decide (source < -h ∨ h≤source))

theorem operands (upper : Bool) (h source probe guard : Int)
    (width : 0<h ∧ 2*h≤W) (one : Endpoint.One upper h source)
    (ordinary : probe=source) (trimmed : guard=source-boundary upper h) :
    Corresponds upper h source probe guard := by
  subst probe guard
  refine ⟨rfl,test _ _ _ width one,?_⟩
  intro a b valid
  obtain ⟨eq,wrap⟩ := wrappedAPI _ _ _ _ _ width one valid
  exact ⟨wrapped _ _ _ _ _ width one valid,eq.trans wrap⟩

#print axioms operands
#print axioms offset
#print axioms wrappedAPI
#print axioms restore
end Callers
