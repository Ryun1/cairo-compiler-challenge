-- One word is consumed from its most significant visible byte. A short
-- word may include arbitrary hidden prefix bits before a shifted slice.
namespace Bytes

abbrev H : Nat := 256^16
abbrev P : Nat := 2^251 + 17*2^192 + 1

def marked (x n : Nat) := (x % 256^n * 256 + 1) * 256^(16-n)
def pack (x n : Nat) := (x * 256^(16-n)) % H * 256 + 256^(16-n)

theorem scale (n : Nat) (h : n ≤ 16) : 256^n * 256^(16-n) = H := by
  rw [← Nat.pow_add, Nat.add_sub_of_le h]

theorem pack_correct (x n : Nat) (h : n ≤ 16) : pack x n = marked x n := by
  unfold pack marked
  rw [← scale n h, Nat.mul_mod_mul_right, Nat.add_mul, Nat.one_mul]
  ac_rfl

theorem no_product_wrap (x n : Nat) (hx : x < H) (hn : 0 < n) :
    x * 256^(16-n) < P := by
  have h : 256^(16-n) ≤ 256^15 := Nat.pow_le_pow_right (by decide) (by omega)
  exact Nat.lt_trans (Nat.lt_of_le_of_lt (Nat.mul_le_mul_left x h)
    (Nat.mul_lt_mul_of_pos_right hx (by decide))) (by decide)

theorem empty (x : Nat) : marked x 0 = H := by
  simp [marked, H, Nat.mod_one]

theorem nonempty (x n : Nat) (hn : n < 16) : marked x (n+1) ≠ H := by
  unfold marked
  rw [← scale (n+1) hn]
  intro e
  have h := Nat.eq_of_mul_eq_mul_right (Nat.pow_pos (by decide : 0 < 256)) e
  rw [Nat.pow_succ] at h
  omega

theorem split (x n : Nat) (hn : n < 16) :
    marked x (n+1) / H = x / 256^n % 256 ∧
    marked x (n+1) % H * 256 = marked x n := by
  let low := (x % 256^n * 256 + 1) * 256^(16-(n+1))
  have bound : low < H := by
    rw [← scale (n+1) hn]
    apply Nat.mul_lt_mul_of_pos_right _ (Nat.pow_pos (by decide))
    have h : x % 256^n < 256^n := Nat.mod_lt _ (Nat.pow_pos (by decide))
    rw [Nat.pow_succ]
    omega
  have eq : low + H * (x / 256^n % 256) = marked x (n+1) := by
    unfold low marked
    rw [← scale (n+1) hn, Nat.pow_succ, Nat.mod_mul]
    simp only [Nat.add_mul]
    ac_rfl
  obtain ⟨q,r⟩ := (Nat.div_mod_unique (by decide : H > 0)).mpr ⟨eq, bound⟩
  refine ⟨q, ?_⟩
  rw [r]
  unfold marked low
  rw [show 16-n = 16-(n+1)+1 by omega, Nat.pow_succ, Nat.mul_assoc]

theorem byte_and_field_bounds (x n : Nat) (hn : n < 16) :
    marked x (n+1) / H < 256 ∧ marked x (n+1) < P ∧ marked x (n+1) % H * 256 < P := by
  have q : marked x (n+1) / H < 256 := by
    rw [(split x n hn).1]
    exact Nat.mod_lt _ (by decide)
  have r : marked x (n+1) % H < H := Nat.mod_lt _ (by decide)
  exact ⟨q, Nat.lt_trans ((Nat.div_lt_iff_lt_mul (by decide : H > 0)).mp q) (by decide),
         Nat.lt_trans (Nat.mul_lt_mul_of_pos_right r (by decide)) (by decide)⟩

def load (x n : Nat) : Nat × Nat :=
  if n ≤ 16 then (marked x n,H) else (marked (x/H) (n-16),marked x 16)

def normalize (s : Nat × Nat) : Nat × Nat := if s.1 = H then (s.2,H) else s
def advance (s : Nat × Nat) : Nat × Nat := normalize (s.1 % H * 256, s.2)

theorem pop (x n : Nat) (hn : n < 31) :
    (load x (n+1)).1 ≠ H ∧ (load x (n+1)).1/H = x / 256^n % 256 ∧
    advance (load x (n+1)) = load x n := by
  by_cases h : n < 16
  · obtain ⟨q,r⟩ := split x n h
    simp only [load, ite_eq_left (show n+1 ≤ 16 by omega), ite_eq_left (show n ≤ 16 by omega)]
    refine ⟨nonempty x n h, q, ?_⟩
    simp only [advance, r, normalize]
    split <;> simp_all
  · have k : n-16 < 16 := by omega
    obtain ⟨q,r⟩ := split (x/H) (n-16) k
    rw [load, ite_eq_right (by omega), show n+1-16 = n-16+1 by omega]
    refine ⟨nonempty (x/H) (n-16) k, ?_, ?_⟩
    · rw [q, Nat.div_div_eq_div_mul, show H * 256^(n-16) = 256^n by
          unfold H
          rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : 16 ≤ n)]]
    · simp only [advance, r, normalize]
      by_cases e : n = 16
      · subst n; simp [load, empty]
      · have pos : n-16 ≠ 0 := by omega
        obtain ⟨j,hj⟩ := Nat.exists_eq_succ_of_ne_zero pos
        rw [load, hj, ite_eq_right (nonempty (x / H) j (by omega)), ite_eq_right (by omega)]

-- Full words skip packing. Their high limb contains at most fifteen bytes.
theorem high_width (x : Nat) (h : x < 256^31) : x/H < 256^15 :=
  (Nat.div_lt_iff_lt_mul (by decide : H > 0)).mpr h

theorem direct_full (x : Nat) (h : x < 256^31) :
    load x 31 = (x/H*65536+256, x%H*256+1) := by
  have r := Nat.mod_eq_of_lt (high_width x h)
  change (marked (x/H) 15, marked x 16) = _
  unfold marked
  rw [r]
  simp [H]
  omega

theorem tail_limb (x : Nat) : marked x 16 = x%H*256+1 := by
  simp [marked, H]

-- The optimized load chooses a limb once. It must discard arbitrary
-- higher bits in the limb for spans which start inside a word.
theorem low_suffix (x n : Nat) (h : n ≤ 16) :
    marked (x%H) n = marked x n := by
  unfold marked
  rw [Nat.mod_mod_of_dvd x (show 256^n ∣ H from ⟨_, (scale n h).symm⟩)]

def digits (x : Nat) : Nat → List Nat
  | 0 => []
  | n+1 => (x/256^n%256) :: digits x n

def stream : Nat → (Nat × Nat) → List Nat × (Nat × Nat)
  | 0, s => ([], s)
  | n+1, s =>
      if s.1 = H then ([], s)
      else
        let r := stream n (advance s)
        (s.1/H :: r.1, r.2)

theorem iterator (x n : Nat) (h : n ≤ 31) :
    stream n (load x n) = (digits x n, (H,H)) := by
  induction n with
  | zero => simp [stream, load, empty, digits]
  | succ n ih =>
    obtain ⟨present,head,next⟩ := pop x n h
    rw [stream, ite_eq_right present, next, head, ih (by omega)]
    rfl

theorem exhausted (n : Nat) : stream n (H,H) = ([],(H,H)) := by
  cases n <;> simp [stream]

theorem chunk_injective (x y n : Nat) :
    digits x n = digits y n → x % 256^n = y % 256^n := by
  induction n with
  | zero => simp [Nat.mod_one]
  | succ n ih =>
    intro e
    simp only [digits, List.cons.injEq] at e
    rw [Nat.pow_succ, Nat.mod_mul, Nat.mod_mul (x:=y), e.1, ih e.2]

def concat : List Nat → List Nat
  | [] => []
  | w::ws => digits w 31 ++ concat ws

theorem width (x n : Nat) : (digits x n).length = n := by
  induction n <;> simp_all [digits]

-- For equal remainders and no offset, byte equality is exactly word
-- equality. The checked length comparison is retained in the Cairo code.
theorem aligned (xs ys : List Nat) (tail : List Nat)
    (hx : ∀ w ∈ xs, w < 256^31) (hy : ∀ w ∈ ys, w < 256^31) :
    concat xs ++ tail = concat ys ++ tail ↔ xs = ys := by
  refine ⟨fun h => ?_, by intro h; rw [h]⟩
  have e := List.append_cancel_right h
  clear h
  induction xs generalizing ys with
  | nil =>
    cases ys with
    | nil => rfl
    | cons y ys => simp [concat, digits] at e
  | cons x xs ih =>
    cases ys with
    | nil => simp [concat, digits] at e
    | cons y ys =>
      simp only [concat] at e
      obtain ⟨first,rest⟩ := List.append_inj e (by rw [width,width])
      have words := chunk_injective x y 31 first
      rw [Nat.mod_eq_of_lt (hx x (by simp)), Nat.mod_eq_of_lt (hy y (by simp))] at words
      subst y
      rw [ih ys (fun w hw => hx w (by simp [hw])) (fun w hw => hy w (by simp [hw])) rest]

#print axioms pack_correct
#print axioms no_product_wrap
#print axioms byte_and_field_bounds
#print axioms low_suffix
#print axioms direct_full
#print axioms iterator
#print axioms exhausted
#print axioms aligned
end Bytes

namespace Bytes
abbrev Q : Nat := 2^123 + 17*2^64

-- Wide branch of u128s_from_felt252. Neither the split nor its guard
-- comes from an assumed honest hint. The path where the quotient equals
-- the field boundary must constrain the remainder to zero.
theorem wide_witness (x hi lo : Nat) (hx : x < P) (hh : hi < H) (hl : lo < H)
    (eq : x = (H*hi+lo)%P) (nonzero : hi ≠ 0)
    (rc : (if hi = Q then lo + (H-1) else hi + (H-Q)) % P < H) :
    x ≥ H ∧ hi = x/H ∧ lo = x%H := by
  unfold H P Q at *
  rw [Nat.mod_eq_of_lt (by split <;> omega)] at rc
  have r : 256^16 * hi + lo < 2^251 + 17*2^192 + 1 := by
    split at rc <;> omega
  rw [Nat.mod_eq_of_lt r] at eq
  omega

theorem narrow_witness (x : Nat) (rc : x < H) :
    x/H = 0 ∧ x%H = x := ⟨Nat.div_eq_of_lt rc,Nat.mod_eq_of_lt rc⟩

#print axioms wide_witness
#print axioms narrow_witness
end Bytes
