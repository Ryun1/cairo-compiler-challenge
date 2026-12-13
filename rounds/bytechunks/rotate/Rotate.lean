-- Concatenate after the parent Bytes.lean and suffix/Aligned.lean.
namespace Bytes
abbrev B : Nat := 256^31

def carry (x d : Nat) := x % 256^(31-d) * 256^d
def top (x d : Nat) := x / 256^(31-d)
def splitHigh (x d : Nat) :=
  ((x/H*256^d % P)*256 % P)/H
def splitLow (x d : Nat) :=
  delta ((x*256^d)%P) ((splitHigh x d * B)%P)

theorem factors (d : Nat) (h : d ≤ 31) : 256^(31-d)*256^d = B := by
  unfold B
  rw [← Nat.pow_add,Nat.sub_add_cancel h]

theorem top_bound (x d : Nat) (hx : x < B) (hd : d ≤ 31) : top x d < 256^d := by
  apply (Nat.div_lt_iff_lt_mul (Nat.pow_pos (by decide : 0 < 256))).mpr
  rw [Nat.mul_comm, factors d hd]
  exact hx

theorem join_bound (x y d : Nat) (hy : y < B) (hd : d ≤ 31) :
    carry x d + top y d < B := by
  have h := top_bound y d hy hd
  have t : (x % 256^(31-d) + 1) * 256^d ≤ B := by
    have m : x % 256^(31-d) + 1 ≤ 256^(31-d) := Nat.mod_lt _ (Nat.pow_pos (by decide))
    exact Nat.le_trans (Nat.mul_le_mul_right (256^d) m) (Nat.le_of_eq (factors d hd))
  unfold carry
  rw [Nat.add_mul,Nat.one_mul] at t
  omega

theorem splitHigh_correct (x d : Nat) (hx : x < B) (hd : d ≤ 15) :
    splitHigh x d = top x d := by
  have hf : 256^d ≤ 256^15 := Nat.pow_le_pow_right (by decide) hd
  have h1 : x / H * 256^d < 256^15 * 256^15 :=
    Nat.mul_lt_mul_of_lt_of_le (high_width x hx) hf (by decide)
  have h2 : x / H * 256^d * 256 < P :=
    Nat.lt_trans (Nat.mul_lt_mul_of_pos_right h1 (by decide)) (by decide)
  have f : 256^(15-d) * (256^d * 256) = H := by
    rw [← Nat.mul_assoc, ← Nat.pow_add, Nat.sub_add_cancel hd]
  unfold splitHigh top
  rw [Nat.mod_eq_of_lt (Nat.lt_trans h1 (by decide : 256^15*256^15 < P)),
      Nat.mod_eq_of_lt h2, Nat.mul_assoc]
  calc
    _ = x / H / 256^(15-d) := by
      exact (congrArg (fun v => x / H * (256^d * 256) / v) f.symm).trans
        (Nat.mul_div_mul_right _ _ (Nat.mul_pos (Nat.pow_pos (by decide)) (by decide)))
    _ = _ := by
      unfold H
      rw [Nat.div_div_eq_div_mul, ← Nat.pow_add, show 16+(15-d)=31-d by omega]

-- Even if x*256^d and top*B each wrap in the field, their difference
-- is the canonical carry. The scaled high limb never wraps.
theorem splitLow_correct (x d : Nat) (hx : x < B) (hd : d ≤ 15) :
    splitLow x d = carry x d := by
  have h : x*256^d = carry x d + top x d * B := by
    unfold carry top
    rw [← factors d (by omega), ← Nat.mul_assoc, ← Nat.add_mul, Nat.mod_add_div']
  have e : carry x d < P := by
    have j := join_bound x 0 d (by decide) (by omega)
    exact Nat.lt_trans (by omega : carry x d < B) (by decide)
  unfold splitLow delta
  rw [splitHigh_correct x d hx hd,h]
  unfold P at *
  omega

theorem field_join (x y d : Nat) (hx : x < B) (hy : y < B) (hd : d ≤ 15) :
    (splitLow x d + splitHigh y d)%P = carry x d + top y d := by
  rw [splitLow_correct x d hx hd, splitHigh_correct y d hy hd]
  exact Nat.mod_eq_of_lt (Nat.lt_trans (join_bound x y d hy (by omega)) (by decide))

def pad (x n : Nat) := x%256^n * 256^(31-n)
def firstPart (x n : Nat) :=
  if n ≤ 16 then (x%H,256^(16-n),0)
  else (x/H,256^(31-n)*256,x%H*256^(31-n))
def buildPad (x n : Nat) :=
  if n = 0 then 0 else
    let (limb,shift,rest) := firstPart x n
    ((limb * shift % P % H * 256^15)%P + rest%P)%P

theorem pad_bound (x n : Nat) (hn : n ≤ 31) : pad x n < B := by
  unfold pad
  rw [← factors n hn, Nat.mul_comm (256^(31-n))]
  exact Nat.mul_lt_mul_of_pos_right (Nat.mod_lt _ (Nat.pow_pos (by decide)))
    (Nat.pow_pos (by decide))

theorem short_part (x n : Nat) (hn : n ≤ 16) :
    (x%H * 256^(16-n))%H = x%256^n * 256^(16-n) := by
  rw [Nat.mod_mul_mod, ← scale n hn, Nat.mul_mod_mul_right]

theorem padded (x n : Nat) (hx : x < P) (hn : n < 31) :
    buildPad x n = pad x n := by
  have bound : pad x n < P := Nat.lt_trans (pad_bound x n (by omega)) (by decide)
  unfold buildPad
  split
  · subst n
    simp [pad,Nat.mod_one]
  · rename_i nz
    dsimp only [firstPart]
    by_cases h : n ≤ 16
    · rw [ite_eq_left h]
      have t := no_product_wrap (x%H) n (Nat.mod_lt _ (by decide)) (by omega)
      simp only [Nat.mod_eq_of_lt t, short_part x n h, Nat.zero_mod, Nat.add_zero,
        Nat.mod_mod, Nat.mul_assoc, ← Nat.pow_add, show 16-n+15 = 31-n by omega]
      exact Nat.mod_eq_of_lt bound
    · rw [ite_eq_right h]
      have hi : x/H < H := (Nat.div_lt_iff_lt_mul (by decide : H > 0)).mpr
        (Nat.lt_trans hx (by decide))
      have s : 256^(31-n)*256 = 256^(16-(n-16)) := by
        rw [show 16-(n-16)=31-n+1 by omega, Nat.pow_succ]
      have t := no_product_wrap (x/H) (n-16) hi (by omega)
      have u : (x/H*256^(16-(n-16)))%H = x/H%256^(n-16)*256^(16-(n-16)) := by
        rw [← scale (n-16) (by omega), Nat.mul_mod_mul_right]
      have f : H * 256^(n-16) = 256^n := by
        unfold H
        rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : 16 ≤ n)]
      have e : x/H%256^(n-16)*256^(16-(n-16))*256^15 + x%H*256^(31-n) = pad x n := by
        unfold pad
        rw [← f,Nat.mod_mul,Nat.add_mul,Nat.add_comm, Nat.mul_assoc, ← Nat.pow_add,
            show 16-(n-16)+15=16+(31-n) by omega, Nat.pow_add]
        unfold H
        ac_rfl
      simp only [s, Nat.mod_eq_of_lt t, u, ← Nat.add_mod, e, Nat.mod_eq_of_lt bound]

#print axioms splitHigh_correct
#print axioms splitLow_correct
#print axioms field_join
#print axioms padded
end Bytes

namespace Bytes

theorem digits_mod (x n : Nat) :
    digits (x%256^n) n = digits x n := by
  induction n generalizing x with
  | zero => rfl
  | succ n ih =>
    rw [digits, digits, Nat.pow_succ, Nat.mod_mul_right_div_self]
    have h := ih (x%(256^n*256))
    rw [Nat.mod_mod_of_dvd _ (show 256^n ∣ 256^n*256 from ⟨256,rfl⟩),ih] at h
    rw [h,Nat.mod_mod]

theorem same_digits (x y n : Nat) :
    x%256^n = y%256^n ↔ digits x n = digits y n := by
  refine ⟨fun h => ?_,chunk_injective x y n⟩
  exact (digits_mod x n).symm.trans ((congrArg (fun w => digits w n) h).trans (digits_mod y n))

theorem residue_difference (x y m : Nat) (hy : y ≤ x) :
    (x-y)%m = 0 ↔ x%m = y%m := by
  rw [Nat.mod_eq_mod_iff]
  constructor
  · intro h
    obtain ⟨k,eq⟩ := Nat.dvd_of_mod_eq_zero h
    refine ⟨0,k,?_⟩
    rw [Nat.zero_mul,Nat.mul_comm k]
    omega
  · rintro ⟨i,j,h⟩
    have h1 : (x-y)+i*m = j*m := by omega
    have h2 := congrArg (fun v => v%m) h1
    simpa only [Nat.add_mul_mod_self_right,Nat.mul_mod_left] using h2

def sameWord (x y k : Nat) : Prop :=
  if k = 0 then x = y else buildPad (delta ((x+B)%P) y) (31-k) = 0

theorem masked_word (x y k : Nat) (hx : x < B) (hy : y < B) (hk : k < 31) :
    sameWord x y k ↔ (digits x 31).drop k = (digits y 31).drop k := by
  rw [digits_drop,digits_drop,← same_digits]
  unfold sameWord
  split
  · subst k
    rw [Nat.mod_eq_of_lt hx,Nat.mod_eq_of_lt hy]
  · have field : delta ((x+B)%P) y = x+B-y := by
      unfold delta P B at *
      omega
    have lim : x+B-y < P := by unfold B P at *; omega
    have f : x+B = x + 256^k*256^(31-k) := by rw [Nat.mul_comm (256^k), factors k (by omega)]
    rw [field,padded _ _ lim (by omega), pad, Nat.mul_eq_zero]
    have pos : 256^(31-(31-k)) ≠ 0 := Nat.ne_of_gt (Nat.pow_pos (by decide))
    simp only [pos,or_false,residue_difference _ _ _ (by omega : y ≤ x+B)]
    rw [f, Nat.add_mul_mod_self_right]

theorem digits_cut (x a b : Nat) :
    digits x (a+b) = digits (x / 256^b) a ++ digits x b := by
  induction a with
  | zero => simp [digits]
  | succ a ih =>
    rw [Nat.succ_add, digits, ih, digits, Nat.div_div_eq_div_mul, ← Nat.pow_add,
        Nat.add_comm b]
    rfl

theorem digits_zero (n : Nat) : digits 0 n = List.replicate n 0 := by
  induction n <;> simp_all [digits,List.replicate_succ]

theorem digit_padding (x n : Nat) (h : n ≤ 31) :
    digits (pad x n) 31 = digits x n ++ List.replicate (31-n) 0 := by
  have s := digits_cut (pad x n) n (31-n)
  rw [Nat.add_sub_of_le h] at s
  rw [s,pad,Nat.mul_div_cancel _ (Nat.pow_pos (by decide)), digits_mod]
  have m : digits (x%256^n * 256^(31-n)) (31-n) = digits 0 (31-n) :=
    (same_digits _ _ _).mp (by simp [Nat.mul_mod_left])
  rw [m,digits_zero]

theorem fused_digits (x y d : Nat) (hy : y < B) (hd : d ≤ 31) :
    digits (carry x d + top y d) 31 =
    (digits x 31).drop d ++ (digits y 31).take d := by
  let w := carry x d + top y d
  have decomposed : w / 256^d = x % 256^(31-d) ∧ w % 256^d = top y d := by
    apply (Nat.div_mod_unique (Nat.pow_pos (by decide : 0 < 256))).mpr
    refine ⟨?_,top_bound y d hy hd⟩
    unfold w carry
    ac_rfl
  have front : (digits y 31).take d = digits (top y d) d := by
    have cut := digits_cut y d (31-d)
    rw [Nat.add_sub_of_le hd] at cut
    rw [cut,List.take_append_of_le_length (by simp only [width,Nat.le_refl])]
    exact List.take_of_length_le (by simp only [width,Nat.le_refl])
  have cut := digits_cut w (31-d) d
  rw [Nat.sub_add_cancel hd] at cut
  rw [cut,decomposed.1,digits_mod,front,digits_drop]
  congr 1
  apply (same_digits _ _ _).mp
  rw [decomposed.2,Nat.mod_eq_of_lt (top_bound y d hy hd)]

#print axioms masked_word
#print axioms digit_padding
#print axioms fused_digits
end Bytes

namespace Bytes

def extend (xs : List Nat) (n : Nat) := xs.take n ++ List.replicate (n-xs.length) 0

theorem extend_prefix (xs ys : List Nat) (n : Nat) (h : xs.length ≤ n) :
    extend (xs ++ ys) n = xs ++ extend ys (n-xs.length) := by
  unfold extend
  rw [List.take_append, List.take_of_length_le h, List.length_append, List.append_assoc,
      Nat.sub_sub]

theorem extend_zeros (xs : List Nat) (n m : Nat) :
    extend (xs ++ List.replicate m 0) n = extend xs n := by
  unfold extend
  rw [List.take_append, List.take_replicate, List.length_append, List.length_replicate,
      List.append_assoc,List.replicate_append_replicate,
      show min (n-xs.length) m + (n-(xs.length+m)) = n-xs.length by omega]

theorem extend_drop (xs : List Nat) (n k : Nat) (h : k ≤ xs.length) :
    (extend xs n).drop k = extend (xs.drop k) (n-k) := by
  unfold extend
  rw [List.drop_append,List.drop_take,List.drop_replicate,List.length_take,List.length_drop,
      show n-xs.length-(k-min n xs.length) = n-k-(xs.length-k) by omega]

def remaining (x d : Nat) (xs : List Nat) := (digits x 31).drop d ++ concat xs

theorem emit_word (x d n : Nat) (xs : List Nat)
    (hy : xs.headD 0 < B) (hd : d ≤ 31) :
    extend (remaining x d xs) (31*(n+1)) =
    digits (carry x d + top (xs.headD 0) d) 31 ++
      extend (remaining (xs.headD 0) d xs.tail) (31*n) := by
  let b := digits (carry x d + top (xs.headD 0) d) 31
  have h : extend (remaining x d xs) (31*(n+1)) =
      extend (b ++ remaining (xs.headD 0) d xs.tail) (31*(n+1)) := by
    unfold b remaining
    rw [fused_digits _ _ _ hy hd,List.append_assoc,← List.append_assoc
      ((digits (xs.headD 0) 31).take d),List.take_append_drop]
    cases xs with
    | cons y ys => rfl
    | nil =>
      simp only [List.headD_nil,List.tail_nil,concat,List.append_nil,digits_zero]
      rw [extend_zeros]
  rw [h, extend_prefix _ _ _ (by unfold b; rw [width]; omega)]
  unfold b
  rw [width,show 31*(n+1)-31 = 31*n by omega]

def combine (x y d : Nat) := (splitLow x d + splitHigh y d)%P

-- Source is represented by full words, one padded tail and a zero
-- default. The finite target determines the number of iterations.
def scan (x d k : Nat) (xs : List Nat) : List Nat → Prop
  | [] => True
  | y::ys =>
    sameWord (combine x (xs.headD 0) d) y k ∧
    scan (xs.headD 0) d 0 xs.tail ys

def bounded (xs : List Nat) : Prop := ∀ w ∈ xs, w < B

theorem pop_bounds (xs : List Nat) (h : bounded xs) :
    xs.headD 0 < B ∧ bounded xs.tail := by
  cases xs with
  | nil => exact ⟨by decide,h⟩
  | cons w ws =>
    exact ⟨h w (by simp),fun u hu => h u (by simp_all)⟩

theorem scan_correct (x d k : Nat) (xs ys : List Nat) (hd : d ≤ 15)
    (hk : k < 31) (hx : x < B) (hxs : bounded xs) (hys : bounded ys) :
    scan x d k xs ys ↔
      (extend (remaining x d xs) (31*ys.length)).drop k = (concat ys).drop k := by
  induction ys generalizing x k xs with
  | nil => simp [scan,extend,concat]
  | cons y ys ih =>
    obtain ⟨first,rest⟩ := pop_bounds xs hxs
    have h1 := hys y (by simp)
    have h2 : bounded ys := fun w hw => hys w (by simp [hw])
    have e : combine x (xs.headD 0) d = carry x d + top (xs.headD 0) d :=
      field_join _ _ _ hx first hd
    have pair := masked_word _ _ k (join_bound x _ d first (by omega)) h1 hk
    have next := ih _ 0 _ (by decide) first rest h2
    simp only [List.drop_zero] at next
    rw [scan,e,pair,next,List.length_cons,emit_word _ _ _ _ first (by omega),concat,
        List.drop_append_of_le_length (by rw [width]; omega),
        List.drop_append_of_le_length (by rw [width]; omega)]
    constructor
    · intro h
      rw [h.1,h.2]
    · intro h
      exact List.append_inj h (by rw [List.length_drop,List.length_drop,width,width])

#print axioms emit_word
#print axioms scan_correct
end Bytes

namespace Bytes

theorem concat_append (xs ys : List Nat) :
    concat (xs ++ ys) = concat xs ++ concat ys := by
  induction xs <;> simp_all [concat]

def frame (xs : List Nat) (x p : Nat) := xs ++ [buildPad x p]

theorem frame_view (xs : List Nat) (x p : Nat) (hx : x < P) (hp : p < 31) :
    concat (frame xs x p) =
      (concat xs ++ digits x p) ++ List.replicate (31-p) 0 := by
  rw [frame,concat_append,padded x p hx hp,concat,digit_padding _ _ (by omega),concat]
  simp

theorem frame_bounded (xs : List Nat) (x p : Nat) (hs : bounded xs)
    (hx : x < P) (hp : p < 31) : bounded (frame xs x p) := by
  intro w hw
  simp only [frame,List.mem_append,List.mem_singleton] at hw
  rcases hw with h|rfl
  · exact hs w h
  · rw [padded x p hx hp]
    exact pad_bound x p (by omega)

def source (preload : Bool) (xs : List Nat) (x p : Nat) :=
  if preload then frame xs x p else 0::frame xs x p
def target (ys : List Nat) (y q : Nat) :=
  if q = 0 then ys else frame ys y q

theorem remaining_view (xs : List Nat) (h : xs ≠ []) (d : Nat) (hd : d ≤ 31) :
    remaining (xs.headD 0) d xs.tail = (concat xs).drop d := by
  cases xs with
  | nil => exact False.elim (h rfl)
  | cons x xs =>
    rw [concat,List.drop_append_of_le_length (by rw [width]; exact hd)]
    rfl

-- i is the source offset, k the target offset.
def orientation (preload : Bool) (i d k : Nat) : Prop :=
  if preload then d+k=i else d+k=31+i

theorem source_view (xs : List Nat) (x p i d k : Nat) (preload : Bool)
    (hx : x < P) (hp : p < 31) (hi : i < 31) (hd : d ≤ 15)
    (ha : i ≤ 31*xs.length+p) (rel : orientation preload i d k) :
    let src := source preload xs x p
    let raw := remaining (src.headD 0) d src.tail
    k ≤ raw.length ∧ raw.drop k = visible xs x p i ++ List.replicate (31-p) 0 := by
  have ne : source preload xs x p ≠ [] := by
    cases preload <;> simp [source,frame]
  have shape : i ≤ (concat xs ++ digits x p).length := by
    rw [List.length_append,concat_length,width]
    exact ha
  dsimp only
  rw [remaining_view _ ne d (by omega),List.drop_drop, List.length_drop,visible_view _ _ _ _ hi]
  cases preload <;> simp only [orientation,source,Bool.false_eq_true,ite_false,ite_true] at *
  · rw [concat,frame_view _ _ _ hx hp,rel,List.drop_append,List.drop_eq_nil_of_le
          (by rw [width]; omega),width,Nat.add_sub_cancel_left,List.nil_append,
          List.drop_append_of_le_length shape]
    rw [List.length_append,width,List.length_append]
    simp only [List.length_replicate]
    exact ⟨by omega, True.intro⟩
  · rw [frame_view _ _ _ hx hp,rel,List.drop_append_of_le_length shape,List.length_append]
    simp only [List.length_replicate]
    exact ⟨by omega, True.intro⟩

theorem target_view (ys : List Nat) (y q k : Nat)
    (hy : y < P) (hq : q < 31) (hk : k < 31) (hb : k ≤ 31*ys.length+q) :
    let dst := target ys y q
    ∃ z, (concat dst).drop k = visible ys y q k ++ List.replicate z 0 := by
  dsimp only
  rw [visible_view _ _ _ _ hk]
  unfold target
  split
  · subst q
    exact ⟨0,by simp [digits]⟩
  · exact ⟨31-q,by rw [frame_view _ _ _ hy hq,
            List.drop_append_of_le_length (by rw [List.length_append,concat_length,width]; exact hb)]⟩

def compareShifted (xs ys : List Nat) (x y p q k d : Nat) (preload : Bool) : Prop :=
  let src := source preload xs x p
  scan (src.headD 0) d k src.tail (target ys y q)

theorem realign (xs ys : List Nat) (x y p q i k d : Nat) (preload : Bool)
    (hx : x < P) (hy : y < P) (hs : bounded xs) (ht : bounded ys)
    (hp : p < 31) (hq : q < 31) (hi : i < 31) (hk : k < 31)
    (ha : i ≤ 31*xs.length+p) (hb : k ≤ 31*ys.length+q)
    (len : 31*xs.length+p-i = 31*ys.length+q-k)
    (hd : d ≤ 15) (rel : orientation preload i d k) :
    compareShifted xs ys x y p q k d preload ↔ visible xs x p i = visible ys y q k := by
  have src : bounded (source preload xs x p) := by
    have frame_ok := frame_bounded xs x p hs hx hp
    unfold source
    split
    · exact frame_ok
    · intro w hw
      rcases List.mem_cons.mp hw with rfl | h
      · decide
      · exact frame_ok w h
  have dst : bounded (target ys y q) := by
    unfold target
    split
    · exact ht
    · exact frame_bounded ys y q ht hy hq
  have s := pop_bounds _ src
  obtain ⟨h,e⟩ := source_view xs x p i d k preload hx hp hi hd ha rel
  obtain ⟨z,t⟩ := target_view ys y q k hy hq hk hb
  have lengths := congrArg List.length t
  rw [List.length_drop,concat_length,List.length_append,List.length_replicate,
      visible_length ys y q k hk] at lengths
  dsimp only [compareShifted]
  rw [scan_correct _ _ _ _ _ hd hk s.1 s.2 dst,extend_drop _ _ _ h,
      e,t,extend_zeros]
  rw [lengths,← len,← visible_length xs x p i hi, extend,
    List.take_of_length_le (by omega),Nat.add_sub_cancel_left]
  exact ⟨List.append_cancel_right,fun eq => by rw [eq]⟩

#print axioms source_view
#print axioms realign
end Bytes

namespace Bytes
-- Equal offsets use the previous dispatch, replacing the first full
-- word comparison by the residue test. A partial-only pair may start
-- at different offsets and compares the common low byte count.
def sameAlignment (xs ys : List Nat) (x y p k : Nat) : Prop :=
  if k = 0 then words xs ys x y p else
    match xs,ys with
    | [],_ => k ≤ p ∧ load x (p-k) = load y (p-k)
    | _::_,[] => False
    | u::us,v::vs => sameWord u v k ∧ words us vs x y p

theorem same_alignment_iff (xs ys : List Nat) (x y p k : Nat)
    (hs : bounded xs) (ht : bounded ys) (hk : k < 31) :
    sameAlignment xs ys x y p k ↔ cmp xs ys x y p k := by
  unfold sameAlignment cmp
  split
  · rfl
  · cases xs with
    | nil => rfl
    | cons u us =>
      cases ys with
      | nil => rfl
      | cons v vs =>
        have m := masked_word u v k (hs u (by simp)) (ht v (by simp)) hk
        rw [digits_drop,digits_drop,← suffix_correct u v (31-k) (by omega)] at m
        exact and_congr m (Iff.rfl)

def later (xs ys : List Nat) (x y p q i k : Nat) : Prop :=
  if xs = [] then i ≤ p ∧ load x (p-i) = load y (p-i)
  else if i-k ≤ 15 then compareShifted xs ys x y p q k (i-k) true
  else compareShifted ys xs y x q p i (31-(i-k)) false

theorem later_correct (xs ys : List Nat) (x y p q i k : Nat)
    (hx : x < P) (hy : y < P) (hs : bounded xs) (ht : bounded ys)
    (hp : p < 31) (hq : q < 31) (hi : i < 31) (hk : k < 31)
    (ha : i ≤ 31*xs.length+p) (hb : k ≤ 31*ys.length+q)
    (len : 31*xs.length+p-i = 31*ys.length+q-k) (gt : k < i) :
    later xs ys x y p q i k ↔ visible xs x p i = visible ys y q k := by
  unfold later
  split
  · subst xs
    simp only [List.length_nil,Nat.mul_zero,Nat.zero_add] at ha len
    have empty : ys.length = 0 := by omega
    have e : ys = [] := List.length_eq_zero_iff.mp empty
    subst ys
    have h : p-i = q-k := by simpa using len
    rw [visible_view _ _ _ _ hi, visible_view _ _ _ _ hk,concat,
        List.nil_append,List.nil_append,digits_drop,digits_drop,← h,
        suffix_correct x y (p-i) (by omega)]
    exact ⟨And.right,fun he => ⟨ha,he⟩⟩
  · split
    · exact realign xs ys x y p q i k (i-k) true hx hy hs ht hp hq hi hk
        ha hb len (by omega) (by simpa [orientation] using Nat.sub_add_cancel (Nat.le_of_lt gt))
    · exact (realign ys xs y x q p k i (31-(i-k)) false hy hx ht hs hq hp hk hi
        hb ha len.symm (by omega) (by simp [orientation]; omega)).trans eq_comm

def comparison (xs ys : List Nat) (x y p q i k : Nat) : Prop :=
  if 31*xs.length+p-i = 31*ys.length+q-k then
    if i = k then sameAlignment xs ys x y p i
    else if k ≤ i then later xs ys x y p q i k
    else later ys xs y x q p k i
  else False

-- All comparison paths agree with the equality of the two byte lists
-- after skipping their hidden prefixes, given valid span layouts and
-- successful checked lengths. The result permits arbitrary high bits
-- of either partial word, even outside the normal append_word contract.
theorem byte_equality (xs ys : List Nat) (x y p q i k : Nat)
    (hx : x < P) (hy : y < P) (hs : bounded xs) (ht : bounded ys)
    (hp : p < 31) (hq : q < 31) (hi : i < 31) (hk : k < 31)
    (ha : i ≤ 31*xs.length+p) (hb : k ≤ 31*ys.length+q) :
    comparison xs ys x y p q i k ↔
    (concat xs ++ digits x p).drop i = (concat ys ++ digits y q).drop k := by
  rw [← visible_view _ _ _ _ hi, ← visible_view _ _ _ _ hk]
  unfold comparison
  split
  · rename_i len
    split
    · subst k
      exact (same_alignment_iff xs ys x y p i hs ht hi).trans
        (shifted_comparison xs ys x y p q i hs ht hp hq hi ha hb len)
    · split
      · exact later_correct xs ys x y p q i k hx hy hs ht hp hq hi hk ha hb len (by omega)
      · exact (later_correct ys xs y x q p k i hy hx ht hs hq hp hk hi hb ha len.symm
          (by omega)).trans eq_comm
  · rename_i h
    refine ⟨False.elim,fun e => h ?_⟩
    rw [← visible_length xs x p i hi, ← visible_length ys y q k hk,e]

#print axioms same_alignment_iff
#print axioms later_correct
#print axioms byte_equality
end Bytes

namespace Bytes
-- The two accepted split paths, including the pointer advance.
-- Neither a quotient hint nor a branch condition is taken on faith.
def witness (x h l r : Nat) : Prop :=
  (x < H ∧ h = 0 ∧ l = x ∧ r = 1) ∨
  (h < H ∧ l < H ∧ h ≠ 0 ∧ x = (H*h+l)%P ∧
   (if h = Q then l+(H-1) else h+(H-Q))%P < H ∧ r = 3)

theorem witness_iff (x h l r : Nat) (hx : x < P) :
    witness x h l r ↔ h = x/H ∧ l = x%H ∧ r = (if x < H then 1 else 3) := by
  constructor
  · rintro (⟨small,rfl,rfl,rfl⟩ | ⟨hh,hl,nz,eq,rc,rfl⟩)
    · have s := narrow_witness _ small
      exact ⟨s.1.symm,s.2.symm,by rw [ite_eq_left small]⟩
    · obtain ⟨large,e,f⟩ := wide_witness _ _ _ hx hh hl eq nz rc
      exact ⟨e,f,by rw [ite_eq_right (by omega)]⟩
  · rintro ⟨rfl,rfl,rfl⟩
    by_cases h : x < H
    · exact Or.inl ⟨h,Nat.div_eq_of_lt h,Nat.mod_eq_of_lt h,by rw [ite_eq_left h]⟩
    · apply Or.inr
      unfold H P Q at *
      split <;> omega

theorem gas_witness (g : Nat) (hg : g < H) :
    (delta g 7490 < H ↔ 7490 ≤ g) ∧
    ((g + (H-7490))%P < H ↔ g < 7490) := by
  unfold delta H P at *
  omega

#print axioms witness_iff
#print axioms gas_witness
end Bytes
