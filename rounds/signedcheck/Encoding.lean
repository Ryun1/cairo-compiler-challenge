namespace Checked.Signed

abbrev P : Int := 3618502788666131213697322783095070105623107215331596699973092056135872020481
abbrev W : Int := 340282366920938463463374607431768211456

example : P = 2^251 + 17*2^192 + 1 := by decide
example : W = 2^128 := by decide

def enc (v : Int) := v % P

theorem canonical (v : Int) : 0 ≤ enc v ∧ enc v < P :=
  ⟨Int.emod_nonneg v (by decide),Int.emod_lt_of_pos v (by decide)⟩

theorem forward (x y : Int) : enc (enc x + enc y) = enc (x+y) :=
  (Int.add_emod x y P).symm

-- A signed subtraction constrains a fresh result z via x = z + y.
-- Solve the field equation in both directions, for arbitrary signs.
theorem backward (x y z : Int) :
    (0 ≤ z ∧ z < P ∧ enc x = enc (z + enc y)) ↔ z = enc (x-y) := by
  unfold enc
  constructor
  · rintro ⟨lo,hi,h⟩
    rw [Int.sub_emod, h, Int.emod_sub_emod, Int.add_sub_cancel, Int.emod_eq_of_lt lo hi]
  · rintro rfl
    refine ⟨(canonical _).1, (canonical _).2, ?_⟩
    rw [Int.emod_add_emod, Int.add_emod_emod, Int.sub_add_cancel]

theorem small (v : Int) (hv : -2*W ≤ v ∧ v < 2*W) :
    enc v = if v < 0 then v+P else v := by
  have scale : 0 < W ∧ 4*W < P := by decide
  unfold enc
  split
  · have h : v % P = (v + P) % P := by
      rw [Int.add_emod v P P]
      simp
    rw [h,Int.emod_eq_of_lt (by omega) (by omega)]
  · rw [Int.emod_eq_of_lt (by omega) (by omega)]

theorem injective (x y : Int) (hx : -W ≤ x ∧ x ≤ W) (hy : -W ≤ y ∧ y ≤ W) :
    enc x = enc y ↔ x = y := by
  have scale : 0 < W ∧ 4*W < P := by decide
  rw [small x (by omega),small y (by omega)]
  split <;> split <;> omega

-- Actual RC obligations per path. The full-width check uses one cell.
def Success (v h : Int) :=
  enc (v + h) < W ∧ (2*h = W ∨ enc (v + W - h) < W)
def Low (v h : Int) := enc (v + W + h) < W
def High (v h : Int) := enc (v - h) < W

theorem paths (v h : Int) (width : 0 < h ∧ 2*h ≤ W)
    (both : -2*h ≤ v ∧ v < 2*h) :
    (Success v h ↔ -h ≤ v ∧ v < h) ∧
    (Low v h ↔ v < -h) ∧ (High v h ↔ h ≤ v) := by
  have scale : 0 < W ∧ 4*W < P := by decide
  unfold Success Low High
  -- The low-side witness v+W+h can be as large as 2.5W, always below P.
  have low : enc (v+W+h) = v+W+h := Int.emod_eq_of_lt (by omega) (by omega)
  rw [low,small (v+h) (by omega),small (v+W-h) (by omega),small (v-h) (by omega)]
  split <;> split <;> split <;> omega

def Admitted (v h a b : Int) :=
  if a ≠ 0 then Success v h else if b ≠ 0 then High v h else Low v h

-- The first hint computes (v+h)%P < 2h. If false, the next computes
-- v%P < W. No bit assumption is required, including on failure.
theorem flags (v h a b : Int) (width : 0 < h ∧ 2*h ≤ W)
    (both : -2*h ≤ v ∧ v < 2*h) :
    Admitted v h a b ↔
      ((a ≠ 0 ↔ enc (v+h) < 2*h) ∧ (a = 0 → (b ≠ 0 ↔ enc v < W))) := by
  have scale : 0 < W ∧ 4*W < P := by decide
  obtain ⟨ok,low,high⟩ := paths v h width both
  unfold Admitted
  rw [small (v+h) (by omega),small v (by omega)]
  by_cases ha : a = 0
  · by_cases hb : b = 0
    · simp [ha,hb,low]
      split <;> split <;> omega
    · simp [ha,hb,high]
      split <;> split <;> omega
  · simp [ha,ok]
    split <;> omega

#print axioms forward
#print axioms backward
#print axioms injective
#print axioms paths
#print axioms flags

end Checked.Signed
