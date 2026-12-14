-- After signed/Signed.lean and charges/Charges.lean.
namespace Weights
open Signed Charges

-- Each emitted term uses exactly the same SSA input as the original.
-- A weight of zero skips an update. Repeated terms may use either sign.
structure Slot where
  key : Nat
  op : Op
  weight : Int

def sign : Op → Int
  | .add => 1
  | .sub => -1

def value (f : Nat → Int) (s : Slot) : Edit := ⟨s.op,f s.key⟩

def coeff (k : Nat) : List Slot → Int
  | [] => 0
  | s::ss => (if k = s.key then sign s.op - s.weight else 0) + coeff k ss

def dot (f : Nat → Int) : List Slot → Int
  | [] => 0
  | s::ss => (sign s.op - s.weight) * f s.key + dot f ss

def clear (k : Nat) (f : Nat → Int) (i : Nat) := if k = i then 0 else f i

theorem erase (k : Nat) (f : Nat → Int) (ss : List Slot) :
    dot f ss = coeff k ss * f k + dot (clear k f) ss := by
  induction ss with
  | nil => simp [dot,coeff]
  | cons s ss ih =>
    rw [dot,dot,coeff,Int.add_mul,ih]
    by_cases h : k = s.key
    · subst k; simp only [clear,ite_true,Int.mul_zero]; omega
    · simp only [clear,ite_eq_right h,Int.zero_mul]; omega

theorem zero (ss : List Slot) (keys : List Nat)
    (eq : ∀ s ∈ ss, coeff s.key ss = 0)
    (f : Nat → Int) (coversKeys : ∀ s ∈ ss, f s.key ≠ 0 → s.key ∈ keys) :
    dot f ss = 0 := by
  induction keys generalizing f with
  | nil =>
    have h : ∀ s ∈ ss, f s.key = 0 := by
      intro s hs
      apply Classical.byContradiction
      intro h
      exact List.not_mem_nil (coversKeys s hs h)
    clear coversKeys eq
    induction ss with
    | nil => rfl
    | cons s ss ih =>
      rw [dot,h s (by simp),Int.mul_zero,Int.zero_add]
      exact ih (by intros x hx; exact h x (by simp [hx]))
  | cons k keys ih =>
    by_cases hk : ∃ s ∈ ss, s.key = k
    · obtain ⟨s,hs,rfl⟩ := hk
      rw [erase s.key,eq s hs,Int.zero_mul,Int.zero_add]
      apply ih
      intro t ht hn
      have hne : s.key ≠ t.key := by
        intro he
        simp [clear,he] at hn
      rw [clear,ite_eq_right hne] at hn
      exact (List.mem_cons.mp (coversKeys t ht hn)).resolve_left (Ne.symm hne)
    · apply ih
      intro s hs hn
      exact (List.mem_cons.mp (coversKeys s hs hn)).resolve_left
        (fun h => hk ⟨s,hs,h⟩)

def plain (f : Nat → Int) (x : Int) : List Slot → Int
  | [] => x
  | s::ss => plain f (exact (value f s) x) ss

def scaled (f : Nat → Int) (x : Int) : List Slot → Int
  | [] => x
  | s::ss => scaled f (x + s.weight * f s.key) ss

theorem deltaEq (f : Nat → Int) (x y : Int) (ss : List Slot) :
    plain f x ss - scaled f y ss = x-y + dot f ss := by
  induction ss generalizing x y with
  | nil => simp [plain,scaled,dot]
  | cons s ss ih =>
    rw [plain,scaled,ih,dot,Int.sub_mul]
    cases s with
    | mk k op w =>
      cases op <;> simp only [exact,value,run,sign,Int.one_mul,Int.neg_mul] <;> omega

theorem same (f : Nat → Int) (x : Int) (ss : List Slot)
    (eq : ∀ s ∈ ss, coeff s.key ss = 0) :
    plain f x ss = scaled f x ss := by
  have h := zero ss (ss.map Slot.key) eq f
    (by intros s hs _; exact List.mem_map.mpr ⟨s,hs,rfl⟩)
  have := deltaEq f x x ss
  omega

def emitted (f : Nat → Int) (x : Int) : List Slot → Int
  | [] => x
  | s::ss => emitted f ((x + (s.weight * (f s.key%P))%P)%P) ss

theorem fieldEq (f : Nat → Int) (x : Int) (ss : List Slot) :
    emitted f (x%P) ss = scaled f x ss % P := by
  induction ss generalizing x with
  | nil => rfl
  | cons s ss ih =>
    have mul : (s.weight * (f s.key%P))%P = (s.weight * f s.key)%P := by
      rw [Int.mul_emod,Int.emod_emod,← Int.mul_emod]
    rw [emitted,scaled,mul,Int.add_emod,Int.emod_emod,Int.emod_emod,← Int.add_emod,ih]

theorem row (r : Range) (f : Nat → Int) (x : Int) (ss : List Slot)
    (eq : ∀ s ∈ ss, coeff s.key ss = 0) :
    promoted r (x%P) (ss.map (value f)) = decode r (emitted f (x%P) ss) := by
  rw [fieldEq,← same f x ss eq]
  clear eq
  induction ss generalizing x with
  | nil => rfl
  | cons s ss ih =>
    rw [List.map_cons,promoted,plain]
    have h : field (value f s) (x%P) = exact (value f s) x % P :=
      representation _ _ _
    rw [h,ih]

#print axioms erase
#print axioms zero
#print axioms same
#print axioms fieldEq
#print axioms row
end Weights
