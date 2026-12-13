namespace Checked.Calls

def asWord (x y : Nat) : Option Nat :=
  let z := (x+y)%prime
  if z < 2^32 then some z else none

def fieldSpec (a b c d : Nat) : Option (List Nat) := do
  let ab ← asWord a b
  let ac ← asWord a c
  let ad ← asWord a d
  let bc ← asWord b c
  let bd ← asWord b d
  let cd ← asWord c d
  return [cd,bd,bc,ad,ac,ab,0]

theorem fieldSafe {x y : Nat} (a : x < 65536) (b : y < 65536) :
    asWord x y = some ((x+y)%prime) := by
  have hp : 2^129 < prime := by decide
  unfold asWord
  rw [Nat.mod_eq_of_lt (by omega)]
  exact ite_eq_left (by omega)

#print axioms fieldSafe
end Checked.Calls
