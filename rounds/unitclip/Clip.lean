/- Unit edge cuts over arbitrary valid typed snapshots. The caller's
   failure continuation, including its original panic code, is retained. -/
namespace Clip

def slice {α : Type} (front : Bool) (xs : List α) : Option (List α) :=
  if xs.length == 0 then none
  else some ((xs.drop (if front then 1 else 0)).take (xs.length-1))

def pop {α : Type} (front : Bool) : List α → Option (List α)
  | [] => none
  | x :: xs => if front then some xs else some (x::xs).dropLast

theorem same {α : Type} (front : Bool) (xs : List α) :
    slice front xs = pop front xs := by
  cases xs <;> cases front <;> simp [slice,pop,List.dropLast_eq_take]

theorem atOffset {α β : Type} (front : Bool) (xs : List α) (start length : Nat)
    (next : Option (List α) → β) :
    next (slice front ((xs.drop start).take length)) =
      next (pop front ((xs.drop start).take length)) := by rw [same]

theorem reuse {α : Type} (front : Bool) (xs rest : List α)
    (known : pop front xs = some rest) : slice front xs = some rest := by
  rw [same,known]

theorem firstError {α β : Type} (front : Bool) (xs : List α) (missing underflow : β)
    (consume : List α → β) :
    (match pop front xs with
    | none => missing
    | some _ => (slice front xs).elim underflow consume) =
    (pop front xs).elim missing consume := by
  rw [same]
  cases pop front xs <;> rfl

theorem mixed {α : Type} (a b : Bool) (xs : List α) :
    (slice a xs).bind (slice b) = (pop a xs).bind (pop b) := by
  rw [same]; congr; funext ys; exact same _ _

def prime : Nat := 2^251 + 17 * 2^192 + 1
def range : Nat := 2^128

/- In the emitted length calculation, u256 and wider types use field
   division. Check invertibility for every supported element width,
   without assuming primality or a 32-bit snapshot length. -/
set_option maxRecDepth 4096 in
theorem widths : ∀ s : Fin 65, s.val ≠ 0 → prime.Coprime s.val := by decide +kernel

theorem cancel (s a b : Nat) (hs : 1 ≤ s ∧ s ≤ 64)
    (small : a < prime) (le : b ≤ a)
    (eq : s*a % prime = s*b % prime) : a = b := by
  have hcop : prime.Coprime s := widths ⟨s,by omega⟩ (by simp;omega)
  obtain ⟨k,l,he⟩ := Nat.mod_eq_mod_iff.mp eq
  have hd : prime ∣ s*a - s*b := by
    rw [show s*a - s*b = l*prime - k*prime by omega]
    exact Nat.dvd_sub (Nat.dvd_mul_left _ _) (Nat.dvd_mul_left _ _)
  rw [←Nat.mul_sub] at hd
  have d := hcop.dvd_of_dvd_mul_left hd
  have := Nat.mod_eq_zero_of_dvd d
  rw [Nat.mod_eq_of_lt (by omega)] at this
  omega

theorem exactLength (size count claimed : Nat) (hs : 1 ≤ size ∧ size ≤ 64)
    (fits : size*count < range) (felt : claimed < prime)
    (proof : size*claimed % prime = size*count % prime) : claimed = count := by
  have h : count < prime := by
    have := Nat.le_mul_of_pos_left count hs.left
    unfold prime range at *
    omega
  by_cases le : count ≤ claimed
  · exact cancel _ _ _ hs felt le proof
  · exact (cancel _ _ _ hs h (by omega) proof.symm).symm

theorem nonempty (size count : Nat) (hs : 1 ≤ size ∧ size ≤ 64)
    (fits : size*count < range) :
    (count % prime ≠ 0 ↔ size*count % prime ≠ 0) := by
  have h := Nat.le_mul_of_pos_left count hs.left
  have lt : size*count < prime := by unfold prime range at *; omega
  rw [Nat.mod_eq_of_lt lt,Nat.mod_eq_of_lt (by omega)]
  simp [Nat.mul_eq_zero, Nat.ne_of_gt hs.left]

theorem clipEnd (size count : Nat) (pos : 0 < count) (front : Bool) :
    size*((if front then 1 else 0)+(count-1)) =
      size*count - (if front then 0 else size) := by
  have h : count = count-1+1 := by omega
  have d := congrArg (fun n => size*n) h
  simp only [Nat.mul_add,Nat.mul_one] at d
  cases front <;> simp [Nat.mul_add] <;> omega

theorem rightCut (size count : Nat)
    (pos : 0 < count) (fits : size*count < range) : size < range := by
  have := Nat.le_mul_of_pos_right size pos
  omega

def P : Int := 2^251 + 17 * 2^192 + 1
def R : Int := 2^128

theorem feasible (cut : Int) (h : 0 ≤ cut ∧ cut < R) : cut%P < R := by
  rw [Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> unfold R at * <;> omega

theorem wrongHint (cut : Int) (h : 0 ≤ cut ∧ cut < R) :
    (-(cut+1))%P ≥ R := by
  rw [← Int.add_mul_emod_self_right _ 1 P,Int.one_mul,Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> unfold R at * <;> omega

theorem wideCounterexample :
    let n := 2^32+2
    let k := 2
    (n-k < 2^32) ≠ (k ≤ n) := by decide

#print axioms same
#print axioms atOffset
#print axioms reuse
#print axioms firstError
#print axioms mixed
#print axioms widths
#print axioms cancel
#print axioms exactLength
#print axioms nonempty
#print axioms clipEnd
#print axioms rightCut
#print axioms feasible
#print axioms wrongHint
#print axioms wideCounterexample
end Clip
