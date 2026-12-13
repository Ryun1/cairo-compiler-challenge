import Std

namespace Checked.Reduction
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

abbrev P : Nat := 2^251 + 17*2^192 + 1
abbrev W : Nat := 2^128
abbrev cap : Nat := 2^64
abbrev A : Nat := 2^123 + 17*2^64

-- All small unsigned from_felt conversions have the same split
-- coefficient for the K = 2 implementation in validate_under_limit.
def small (limit : Nat) := 0 < limit ∧ limit ≤ cap
def B (limit : Nat) := 2*A+1-limit

theorem parameters (t : Nat) (h : small t) :
    A ≤ B t ∧ B t < W-2 ∧ A*(W-2)+B t = P-t ∧
    (P-t)/(W-2) = A ∧ (P-t)%(W-2) = B t := by
  have h₀ : A*(W-2)+2*A+1=P := by decide
  have h₁ : cap < A := by decide
  have h₂ : 2*A+1 < W-2 := by decide
  have h₃ : (W-2)*A = A*(W-2) := Nat.mul_comm _ _
  unfold small at h
  unfold B
  refine ⟨by omega,by omega,by omega,?_⟩
  apply (Nat.div_mod_unique (by decide : 0 < W-2)).mpr
  omega

-- A nonzero hint checks both the raw value and the shifted value.
def hit (t v : Nat) := v < W ∧ (v+(W-t))%P < W

theorem hit_iff (t v : Nat) (h : small t) : hit t v ↔ v < t := by
  have big : 2*W<P := by decide
  have base : cap<W := by decide
  unfold small at h
  unfold hit
  constructor
  · rintro ⟨lo,hi⟩
    rw [Nat.mod_eq_of_lt (by omega)] at hi
    omega
  · intro hv
    rw [Nat.mod_eq_of_lt (by omega : v+(W-t)<P)]
    omega

-- The zero branch uses a linear split for v-t. The two temporaries
-- x*A and x*A+y are observed only through field equalities.
def miss (t v x y : Nat) :=
  y < W ∧ (y+(W-B t))%P < W ∧ x < W ∧ x ≠ W-1 ∧
  v = ((((x*A)%P+y)%P)+t)%P

theorem split_spec (t v x y : Nat) (h : small t) :
    miss t v x y ↔ x ≤ W-2 ∧ y < B t ∧ v = x*A+y+t := by
  obtain ⟨_,hb,eq,_,_⟩ := parameters _ h
  have big : 2*W<P := by decide
  have base : cap<W := by decide
  have upper (hx : x ≤ W-2) : x*A ≤ A*(W-2) := by
    rw [Nat.mul_comm]
    exact Nat.mul_le_mul_left _ hx
  unfold small at h
  constructor
  · rintro ⟨hy,fix,hx,ne,e⟩
    rw [Nat.mod_eq_of_lt (by omega)] at fix
    have := upper (by omega)
    have h₃ : x*A+y+t < P := by omega
    rw [Nat.mod_add_mod (x*A) P y,Nat.mod_add_mod,Nat.mod_eq_of_lt h₃] at e
    omega
  · rintro ⟨hx,hy,rfl⟩
    have := upper hx
    have h₃ : x*A+y+t < P := by omega
    unfold miss
    rw [Nat.mod_eq_of_lt (by omega : y+(W-B t)<P),
        Nat.mod_add_mod (x*A) P y,Nat.mod_add_mod,Nat.mod_eq_of_lt h₃]
    omega

theorem miss_iff (t v : Nat) (h : small t) (hv : v<P) :
    (∃ x y, miss t v x y) ↔ t ≤ v := by
  constructor
  · rintro ⟨x,y,hxy⟩
    have := (split_spec _ _ _ _ h).mp hxy
    omega
  · intro hg
    obtain ⟨ha,_,eq,_,_⟩ := parameters _ h
    have he := Nat.div_add_mod (v-t) A
    have hr := Nat.mod_lt (v-t) (by decide : 0<A)
    by_cases capHit : (v-t)/A ≤ W-2
    · refine ⟨(v-t)/A,(v-t)%A,(split_spec _ _ _ _ h).mpr ⟨capHit,by omega,?_⟩⟩
      rw [Nat.mul_comm]
      omega
    · have big := Nat.mul_le_mul_left A (Nat.le_of_not_ge capHit)
      refine ⟨W-2,v-t-A*(W-2),(split_spec _ _ _ _ h).mpr ⟨Nat.le_refl _,by omega,?_⟩⟩
      rw [Nat.mul_comm]
      omega

-- At width 128 the compiler checks the high word against (P-1)/W.
-- Equality is allowed only when the low word is zero.
def overflow (v x y : Nat) :=
  x < W ∧ y < W ∧ x ≠ 0 ∧
  (if x = A then (y+(W-1))%P else (x+(W-A))%P) < W ∧
  v = ((x*W)%P+y)%P

theorem overflow_spec (v x y : Nat) :
    overflow v x y ↔ 0 < x ∧ (x < A ∨ (x = A ∧ y = 0)) ∧ y < W ∧ v = x*W+y := by
  have big : 2*W<P := by decide
  have base : A<W := by decide
  have cap₀ : A*W=P-1 := by decide
  have cap₁ : (A-1)*W+W=P-1 := by decide
  have upper (low : x < A ∨ (x=A ∧ y=0)) (hy : y<W) : x*W+y<P := by
    rcases low with hx|⟨rfl,rfl⟩
    · have := Nat.mul_le_mul_right W (by omega : x≤A-1)
      omega
    · omega
  constructor
  · rintro ⟨hx,hy,nz,r,e⟩
    have low : x < A ∨ (x=A ∧ y=0) := by
      split at r <;> rw [Nat.mod_eq_of_lt (by omega)] at r <;> omega
    have := upper low hy
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt this] at e
    omega
  · rintro ⟨nz,low,hy,rfl⟩
    have := upper low hy
    unfold overflow
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt this]
    refine ⟨by omega,hy,by omega,?_,rfl⟩
    split <;> rw [Nat.mod_eq_of_lt (by omega)] <;> omega

theorem overflow_iff (v : Nat) (hv : v<P) :
    (∃ x y, overflow v x y) ↔ W ≤ v := by
  constructor
  · rintro ⟨x,y,h⟩
    obtain ⟨nz,_,_,eq⟩ := (overflow_spec _ _ _).mp h
    have := Nat.mul_le_mul_right W (show 1 ≤ x from nz)
    omega
  · intro hw
    refine ⟨v/W,v%W,(overflow_spec ..).mpr ?_⟩
    have lore := Nat.div_add_mod v W
    rw [Nat.mul_comm] at lore
    have hr := Nat.mod_lt v (by decide : 0<W)
    have nz : 0 < v/W := Nat.div_pos hw (by decide)
    have eq : A*W=P-1 := by decide
    by_cases h : v/W < A
    · exact ⟨nz,Or.inl h,hr,lore.symm⟩
    · have ge := Nat.mul_le_mul_right W (Nat.le_of_not_gt h)
      have hi : v/W ≤ A := by
        apply Nat.le_of_not_gt
        intro z
        have := Nat.mul_le_mul_right W (show A+1 ≤ v/W from z)
        rw [Nat.add_mul] at this
        omega
      exact ⟨nz,Or.inr ⟨by omega,by omega⟩,hr,lore.symm⟩

def permits (t v f : Nat) :=
  if t = W then
    if f = 0 then ∃ x y, overflow v x y else v < W
  else
    if f = 0 then ∃ x y, miss t v x y else hit t v

def width (t : Nat) := small t ∨ t = W

theorem admissible (t v f : Nat) (h : width t) (hv : v<P) :
    permits t v f ↔ (f = 0 ↔ t ≤ v) := by
  unfold permits
  by_cases ht : t = W
  · subst t
    by_cases hf : f = 0 <;> simp [hf,overflow_iff _ hv] <;> omega
  · have sm : small t := Or.resolve_right h ht
    by_cases hf : f = 0 <;> simp [ht,hf,miss_iff _ _ sm hv,hit_iff _ _ sm] <;> omega

#print axioms admissible
end Checked.Reduction
