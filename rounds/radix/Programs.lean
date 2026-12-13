namespace Checked.Returns

theorem narrow (x y : Nat) (hx : x < 2^64) (hy : y < 2^64) : x*y < 2^128 := by
  have h := Nat.mul_le_mul (show x ≤ 2^64-1 by omega) (show y ≤ 2^64-1 by omega)
  omega

theorem widen_ok (x y : Nat) (hx : x < 2^64) (hy : y < 2^64) :
    runCode widen [y,x] = some [x*y,0,0] ∧ x*y < 2^128 := by
  have h := narrow x y hx hy
  have hp : 2^128 < prime := by decide
  change some [(x*y)%prime,0,0] = _ ∧ _
  rw [Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,h⟩

-- No unverified choice of the two words can change the returned pair.
theorem wide_ok (x y hi lo : Nat) (hx : x < 2^64) (hy : y < 2^64) :
    Guarantee.original x y hi lo ↔
    execute (assemble wide 0) 1 2 32 0 [y,x] [] [] [] = some ([hi,lo],[]) := by
  rw [Guarantee.original_iff, Guarantee.eliminate _ _ _ _ (by omega) (narrow x y hx hy)]
  change _ ↔ some ([0,(x*y)%prime], ([] : Writes)) = some ([hi,lo],[])
  simp [eq_comm]

theorem words_ok (x y z t : Nat)
    (hx : x < 2^32) (hy : y < 2^32) (hz : z < 2^32) (ht : t < 2^32) :
    let out := x*2^96 + y*2^64 + z*2^32 + t
    runCode words [t,z,y,x] = some [out,0,0] ∧ out < 2^128 := by
  have hp : 2^128 < prime := by decide
  change some [(((((x*2^96)%prime + (y*2^64)%prime)%prime +
      (z*2^32)%prime)%prime) + t)%prime,0,0] = _ ∧ _
  rw [Nat.mod_eq_of_lt (show x*2^96 < prime by omega),
      Nat.mod_eq_of_lt (show y*2^64 < prime by omega),
      Nat.mod_eq_of_lt (show x*2^96 + y*2^64 < prime by omega),
      Nat.mod_eq_of_lt (show z*2^32 < prime by omega),
      Nat.mod_eq_of_lt (show x*2^96 + y*2^64 + z*2^32 < prime by omega),
      Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,by omega⟩

#print axioms widen_ok
#print axioms wide_ok
#print axioms words_ok
end Checked.Returns
