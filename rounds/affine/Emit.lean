-- The caller supplies a single u8 in fp-3. In this fragment the only
-- optional temporary is a product, three cells before the final write.
namespace Affine
def frame := "[fp + -3]"
def push (expr : String) := "[ap + 0] = " ++ expr ++ ", ap++;"

def render (m k : Nat) : List String :=
  let product := frame ++ " * " ++ toString m
  let tmp := m ≠ 1 ∧ k ≠ 0
  let prefixOps := if tmp then [push product] else []
  let ref := if tmp then "[ap + -3]" else frame
  let expr := if k = 0 then (if m = 1 then frame else product)
              else ref ++ " + " ++ toString k
  prefixOps ++ [push "0", push "0", push expr, "ret;"]

-- The return payload is the field value, preceded by two zero cells.
def word (m k x : Nat) := ((x*m)%Guard.P + k)%Guard.P

-- For reverse, the executed high arm writes 4*x into a temporary
-- and uses a field constraint on the returned value to subtract 37.
def reverseAccepts (x y : Nat) : Prop :=
  ∃ lt r, Guard.cert lt x 10 r ∧
    (if lt then y = 0 else y < Guard.P ∧ (x*4)%Guard.P = (y+37)%Guard.P)

theorem reverse_correct (x y : Nat) (hx : x ≤ 255) :
    reverseAccepts x y ↔ y = if x < 10 then 0 else (x-10)*4+3 := by
  have hp : 2^129 < Guard.P := by decide
  have eq (lt : Bool) (r : Nat) := Guard.split_exact lt x 10 r (by unfold Guard.R; omega) (by decide)
  simp only [reverseAccepts,eq,Nat.mod_eq_of_lt (show x*4 < Guard.P by omega)]
  constructor
  · rintro ⟨lt,_,⟨h,_⟩,out⟩
    cases lt <;> simp at h out
    · by_cases small : y+37 < Guard.P
      · rw [Nat.mod_eq_of_lt small] at out
        split <;> omega
      · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)] at out
        omega
    · split <;> omega
  · intro h
    by_cases branch : x < 10
    · exact ⟨true,_,⟨by simp [branch], rfl⟩, by simpa [branch] using h⟩
    · refine ⟨false,_,⟨by simp [branch],rfl⟩, ?_⟩
      simp [branch] at h
      simp only [Bool.false_eq_true,ite_false,Nat.mod_eq_of_lt (show y+37 < Guard.P by omega)]
      omega

#print axioms reverse_correct
end Affine
