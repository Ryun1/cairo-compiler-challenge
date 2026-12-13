import Std
namespace Fusion
abbrev R := 2^128
abbrev P := 2^251 + 17 * 2^192 + 1

-- Both checks have the same error continuation. The intermediate sum
-- is invisible on both paths. Operands may be arbitrary unsigned values.
def add (limit a : Nat) : List Nat → Option Nat
  | [] => some a
  | x::xs => if a+x ≤ limit then add limit (a+x) xs else none

def sub (a : Nat) : List Nat → Option Nat
  | [] => some a
  | x::xs => if x ≤ a then sub (a-x) xs else none

theorem delay_add (limit a : Nat) (xs : List Nat) (ha : a ≤ limit) :
    add limit a xs = if a + xs.sum ≤ limit then some (a+xs.sum) else none := by
  induction xs generalizing a with
  | nil => simp [add,ha]
  | cons x xs ih =>
    rw [List.sum_cons,add]
    split
    · next h => rw [ih _ h, Nat.add_assoc]
    · rw [ite_eq_right (by omega)]

theorem delay_sub (a : Nat) (xs : List Nat) :
    sub a xs = if xs.sum ≤ a then some (a-xs.sum) else none := by
  induction xs generalizing a with
  | nil => simp [sub]
  | cons x xs ih =>
    rw [List.sum_cons,sub]
    split
    · rw [ih,Nat.sub_sub]
      split <;> split <;> first | rfl | omega
    · rw [ite_eq_right (by omega)]

theorem width (a m : Nat) (xs : List Nat) (h : a ≤ m)
    (hs : ∀ x ∈ xs, x ≤ m) (size : (xs.length+1)*m < R) : a+xs.sum < R := by
  have bound : xs.sum ≤ xs.length*m := by
    clear size
    induction xs with
    | nil => simp
    | cons x xs ih =>
      simp only [List.sum_cons,List.length_cons,Nat.succ_mul]
      rw [Nat.add_comm (xs.length*m)]
      exact Nat.add_le_add (hs x (by simp)) (ih fun v hv => hs v (by simp [hv]))
  rw [Nat.succ_mul] at size
  omega

-- One CASM range-check cell on either branch. Even a malicious hint
-- must prove a valid witness. The subtraction arm uses the canonical
-- field representative of a possibly negative mathematical result.
def upper (y b : Nat) (out : Option Nat) : Prop :=
  ∃ r, r < R ∧ match out with
    | some v => v = y ∧ r = (y+(R-b))%P
    | none => y = (r+b)%P

def lower (y : Nat) (out : Option Nat) : Prop :=
  ∃ r, r < R ∧ match out with
    | some v => v = y ∧ r = y
    | none => r = (y+R)%P

theorem checked_sum (m a : Nat) (xs : List Nat) (ha : a ≤ m) (hm : m < R)
    (h : a+xs.sum < R) (out : Option Nat) :
    upper ((a+xs.sum)%P) (m+1) out ↔ out = add m a xs := by
  have hp : R + R < P := by decide
  rw [delay_add _ _ _ ha,Nat.mod_eq_of_lt (by omega)]
  cases out with
  | some v =>
    simp [upper, Nat.mod_eq_of_lt (show a+xs.sum+(R-(m+1))<P by omega)]
    omega
  | none =>
    simp only [upper]
    constructor
    · rintro ⟨r,hr,eq⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      rw [ite_eq_right (by omega)]
    · intro e
      split at e
      · contradiction
      · exact ⟨a+xs.sum-(m+1),by omega, by rw [Nat.mod_eq_of_lt (by omega)]; omega⟩

theorem checked_difference (a : Nat) (xs : List Nat) (h : a+xs.sum < R) (out : Option Nat) :
    lower ((a+P-xs.sum)%P) out ↔ out = sub a xs := by
  have hp : R + R < P := by decide
  rw [delay_sub]
  by_cases valid : xs.sum ≤ a
  · rw [ite_eq_left valid,Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    cases out <;> simp [lower, Nat.mod_eq_of_lt (show a+P-xs.sum-P+R<P by omega)] <;> omega
  · rw [ite_eq_right valid,Nat.mod_eq_of_lt (by omega)]
    have eq : (a+P-xs.sum+R)%P = a+P-xs.sum+R-P := by
      rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
    cases out <;> simp [lower,eq] <;> omega

#print axioms checked_sum
#print axioms checked_difference
end Fusion

namespace Fusion
-- A field subtraction is a constraint on a witness, not an unchecked
-- natural subtraction. Read each CASM instruction in its actual direction.
def minusCells (y : Nat) : Nat → List Nat → Prop
  | a, [] => a = y
  | a, x :: xs => ∃ t, t < P ∧ a = (t+x)%P ∧ minusCells y t xs

def plusCells (y : Nat) : Nat → List Nat → Prop
  | a, [] => a = y
  | a, x :: xs => ∃ t, t = (a+x)%P ∧ plusCells y t xs

theorem plus_exact (a y : Nat) (xs : List Nat) (ha : a<P) :
    plusCells y a xs ↔ y=(a+xs.sum)%P := by
  induction xs generalizing a with
  | nil => simp [plusCells,Nat.mod_eq_of_lt ha,eq_comm]
  | cons x xs ih =>
    simp only [plusCells,List.sum_cons]
    simp [ih _ (Nat.mod_lt (a+x) (show 0<P by decide)),Nat.mod_add_mod,Nat.add_assoc]

theorem minus_exact (a y : Nat) (xs : List Nat) (hy : y<P) :
    minusCells y a xs ↔ a=(y+xs.sum)%P := by
  induction xs generalizing a with
  | nil => simp [minusCells,Nat.mod_eq_of_lt hy]
  | cons x xs ih =>
    simp only [minusCells,List.sum_cons,ih]
    simp [Nat.mod_lt _ (show 0<P by decide), Nat.mod_add_mod,Nat.add_assoc,Nat.add_comm xs.sum x]

theorem reverse_cell (a s y : Nat) (ha : a+s < R) (hy : y<P) :
    a=(y+s)%P ↔ y=(a+P-s)%P := by
  have hp : R+R < P := by decide
  by_cases k : y+s<P
  · rw [Nat.mod_eq_of_lt k]
    by_cases l : s ≤ a
    · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
  · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    by_cases l : s ≤ a
    · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega

theorem sum_program (m a : Nat) (xs : List Nat) (ha : a ≤ m) (hm : m < R)
    (hs : ∀ x ∈ xs, x ≤ m) (size : (xs.length+1)*m < R) (out : Option Nat) :
    (∃ y, y<P ∧ plusCells y a xs ∧ upper y (m+1) out) ↔ out = add m a xs := by
  have hp : R+R < P := by decide
  simp only [plus_exact _ _ _ (show a<P by omega)]
  rw [← checked_sum m a xs ha hm (width a m xs ha hs size)]
  constructor
  · rintro ⟨y,_,rfl,h⟩
    exact h
  · exact fun h => ⟨_,Nat.mod_lt _ (by omega),rfl,h⟩

theorem difference_program (m a : Nat) (xs : List Nat) (ha : a ≤ m)
    (hs : ∀ x ∈ xs, x ≤ m) (size : (xs.length+1)*m < R) (out : Option Nat) :
    (∃ y, y<P ∧ minusCells y a xs ∧ lower y out) ↔ out = sub a xs := by
  have h := width a m xs ha hs size
  have hp : R+R < P := by decide
  rw [← checked_difference a xs h]
  have eq (y : Nat) (hy : y<P) := (minus_exact a y xs hy).trans (reverse_cell _ _ y h hy)
  constructor
  · rintro ⟨y,hy,hc,ho⟩
    rwa [← (eq y hy).mp hc]
  · intro ho
    have hy := Nat.mod_lt (a+P-xs.sum) (show 0<P by omega)
    exact ⟨_,hy,(eq _ hy).mpr rfl,ho⟩

#print axioms sum_program
#print axioms difference_program
end Fusion
