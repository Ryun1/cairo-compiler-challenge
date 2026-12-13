import Std

namespace Affine

-- Checked natural operations. Subtraction fails on underflow. Every
-- intermediate value must fit the limit attached to that operation.
inductive Op where
  | add (k : Nat)
  | sub (k : Nat)
  | mul (k : Nat)
  deriving Repr

def eval (limit x : Nat) : Op → Option Nat
  | .add k => if x+k ≤ limit then some (x+k) else none
  | .sub k => if k ≤ x ∧ x-k ≤ limit then some (x-k) else none
  | .mul k => if x*k ≤ limit then some (x*k) else none

def slope : Op → Nat
  | .mul k => k
  | _ => 1

def run (x : Nat) : List (Op × Nat) → Option Nat
  | [] => some x
  | (op,lim)::tail => (eval lim x op).bind (fun v => run v tail)

def factor : List (Op × Nat) → Nat
  | [] => 1
  | (op,_)::tail => slope op * factor tail

-- The certificate is independently checked on the two endpoints of
-- every link. The entire interval is safe, including each subtraction.
inductive Valid : Nat → Nat → Nat → Nat → List (Op × Nat) → Prop where
  | nil (a b : Nat) : Valid a b a b []
  | cons {a b c d e f lim op rest} :
      eval lim a op = some c → eval lim b op = some d →
      Valid c d e f rest → Valid a b e f ((op,lim)::rest)

theorem step (op : Op) (a b c d t lim : Nat) (ht : a+t ≤ b)
    (lo : eval lim a op = some c) (hi : eval lim b op = some d) :
    eval lim (a+t) op = some (c+t*slope op) ∧ c+t*slope op ≤ d := by
  cases op with
  | add k =>
    simp [eval,slope] at *
    omega
  | sub k =>
    simp [eval,slope] at *
    omega
  | mul k =>
    have hm := Nat.mul_le_mul_right k ht
    simp [eval,slope,Nat.add_mul] at *
    omega

theorem interpolate {a b c d code} (ok : Valid a b c d code)
    (t : Nat) (ht : a+t ≤ b) :
    run (a+t) code = some (c+t*factor code) := by
  induction ok generalizing t with
  | nil => simp [factor,run]
  | @cons a b l h c d limit op rest lo hi _ ih =>
    obtain ⟨hx, bound⟩ := step op a b l h t limit ht lo hi
    simp only [run,factor,hx,Option.bind_some, ← Nat.mul_assoc]
    exact ih _ bound

theorem width {a b c d code} (ok : Valid a b c d code) (h : a ≤ b) :
    (b-a)*factor code = d-c := by
  have last : run b code = some d := by
    clear h
    induction ok with
    | nil => rfl
    | cons _ hi _ ih => simp [run,hi,ih]
  have eq := interpolate ok (b-a) (by omega)
  rw [Nat.add_sub_of_le h,last] at eq
  simp at eq
  omega

theorem equivalent {a b c d code alternative} (source : Valid a b c d code)
    (candidate : Valid a b c d alternative) (strict : a < b)
    (x : Nat) (hx : a ≤ x ∧ x ≤ b) :
    run x code = run x alternative ∧ ∃ y, run x code = some y := by
  have prod := (width source (by omega)).trans (width candidate (by omega)).symm
  have same := Nat.eq_of_mul_eq_mul_left (show 0 < b-a by omega) prod
  have old := interpolate source (x-a) (by omega)
  have new := interpolate candidate (x-a) (by omega)
  rw [Nat.add_sub_of_le hx.1,same] at old
  rw [Nat.add_sub_of_le hx.1] at new
  exact ⟨old.trans new.symm,_,old⟩

-- Includes all cost tokens and the AP and size components. Any target
-- assigning nonnegative weights can use a componentwise improvement.
def cost : List (Nat × Nat × Nat) → Nat × Nat
  | [] => (0,0)
  | (w,a,b)::rest => (w*a+(cost rest).1, w*b+(cost rest).2)

theorem no_regression (xs : List (Nat × Nat × Nat))
    (ok : ∀ row ∈ xs, row.2.1 ≤ row.2.2) : (cost xs).1 ≤ (cost xs).2 := by
  induction xs with
  | nil => exact Nat.le_refl 0
  | cons row tail ih =>
    obtain ⟨w,a,b⟩ := row
    apply Nat.add_le_add (Nat.mul_le_mul_left w (show a ≤ b from ok _ (List.mem_cons_self)))
    exact ih (fun r hr => ok r (List.mem_cons_of_mem _ hr))

#print axioms equivalent
#print axioms no_regression
end Affine
