import Std

namespace Lanes

set_option maxRecDepth 4096
set_option maxHeartbeats 1200000

def P : Nat := 2^251 + 17 * 2^192 + 1
abbrev Byte := Fin 256
def pack : List Byte → Nat
  | [] => 0
  | b::bs => b.val + 256 * pack bs

theorem small (l : List Byte) : pack l < 256^l.length := by
  induction l with
  | nil => decide
  | cons x xs ih =>
    rw [pack, List.length_cons, Nat.pow_succ]
    omega

def mask : List Bool → Nat
  | [] => 0
  | f::fs => (if f then 255 else 0) + 256 * mask fs

def pick : List Byte → List Bool → Nat
  | x::xs, f::fs => (if f then x.val else 0) + 256 * pick xs fs
  | _, _ => 0

theorem head (a b : Byte) (x y : Nat) :
    (a.val + 256*x) &&& (b.val + 256*y) = (a.val &&& b.val) + 256 * (x &&& y) := by
  have h := Nat.shiftRight_and_distrib (i:=8) (a:=a.val + 256*x) (b:=b.val + 256*y)
  simp only [Nat.shiftRight_eq_div_pow, show 2^8 = 256 by decide,
    Nat.add_mul_div_left _ _ (show 0 < 256 by decide), Nat.div_eq_of_lt a.isLt,
    Nat.div_eq_of_lt b.isLt, Nat.zero_add] at h
  have g := Nat.and_mod_two_pow (n:=8) (a:=a.val + 256*x) (b:=b.val + 256*y)
  simp only [show 2^8 = 256 by decide, Nat.add_mul_mod_self_left,
    Nat.mod_eq_of_lt a.isLt, Nat.mod_eq_of_lt b.isLt] at g
  rw [← g, ← h, Nat.mod_add_div]

theorem pick_correct (l : List Byte) (flags : List Bool) :
    pack l &&& mask flags = pick l flags := by
  induction l generalizing flags with
  | nil => simp [pack, pick]
  | cons a xs ih =>
    cases flags with
    | nil => simp [mask, pick]
    | cons f fs =>
      cases f
      · change (a.val + 256 * pack xs) &&& ((0 : Byte).val + 256 * mask fs) =
          0 + 256 * pick xs fs
        rw [head, ih, show (0 : Byte).val = 0 by decide, Nat.and_zero]
      · change (a.val + 256 * pack xs) &&& ((255 : Byte).val + 256 * mask fs) =
          a.val + 256 * pick xs fs
        rw [head, ih, show (255 : Byte).val = 2^8-1 by decide,
            Nat.and_two_pow_sub_one_of_lt_two_pow (n:=8) a.isLt]

-- Each CASM stage takes the AND output of the bitwise builtin, multiplies
-- by the shift minus one, and adds the previous value in the Cairo field.
def step (x m k : Nat) := (x + (x &&& m) * k % P) % P

theorem step_eq (xs ys : List Byte) (flags : List Bool) (k : Nat)
    (h : pack xs + pick xs flags * k = pack ys) (short : ys.length ≤ 31) :
    step (pack xs) (mask flags) k = pack ys := by
  rw [step, pick_correct, Nat.add_mod_mod, h, Nat.mod_eq_of_lt]
  exact Nat.lt_trans (small ys)
    (Nat.lt_of_le_of_lt (Nat.pow_le_pow_right (by decide) short) (by decide))

theorem permute (a b c d e f g h i j k l m n o p : Byte) :
    let x := pack [a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p]
    let t := step x 0x00ff00ff00ff00ff00ff00ff00ff00ff 65535
    let u := step t 0x00ffff0000ffff0000ffff0000ffff00 4294967295
    let v := step u 0x00ffffffff00000000ffffffff000000 18446744073709551615
    step v 0x00ffffffffffffffff00000000000000 340282366920938463463374607431768211455 =
      pack [p,o,n,m,l,k,j,i,h,g,f,e,d,c,b,a] * 2^120 := by
  dsimp only
  have s0 : step (pack [a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p]) 0xff00ff00ff00ff00ff00ff00ff00ff 65535 =
      pack [0,b,a,d,c,f,e,h,g,j,i,l,k,n,m,p,o] := by
    rw [show 0xff00ff00ff00ff00ff00ff00ff00ff = mask [true,false,true,false,true,false,true,false,true,false,true,false,true,false,true,false] by decide]
    apply step_eq _ _ _ _ _ (by simp)
    simp only [pick, pack, ite_true, Bool.false_eq_true, ite_false, show (0 : Byte).val = 0 by decide,
      Nat.zero_add, Nat.add_zero, Nat.mul_zero, Nat.mul_add, ← Nat.mul_assoc, Nat.reduceMul]
    omega
  rw [s0]
  have s1 : step (pack [0,b,a,d,c,f,e,h,g,j,i,l,k,n,m,p,o]) 0xffff0000ffff0000ffff0000ffff00 4294967295 =
      pack [0,0,0,d,c,b,a,h,g,f,e,l,k,j,i,p,o,n,m,0] := by
    rw [show 0xffff0000ffff0000ffff0000ffff00 = mask [false,true,true,false,false,true,true,false,false,true,true,false,false,true,true,false] by decide]
    apply step_eq _ _ _ _ _ (by simp)
    simp only [pick, pack, ite_true, Bool.false_eq_true, ite_false, show (0 : Byte).val = 0 by decide,
      Nat.zero_add, Nat.add_zero, Nat.mul_zero, Nat.mul_add, ← Nat.mul_assoc, Nat.reduceMul]
    omega
  rw [s1]
  have s2 : step (pack [0,0,0,d,c,b,a,h,g,f,e,l,k,j,i,p,o,n,m,0]) 0xffffffff00000000ffffffff000000 18446744073709551615 =
      pack [0,0,0,0,0,0,0,h,g,f,e,d,c,b,a,p,o,n,m,l,k,j,i,0,0,0,0] := by
    rw [show 0xffffffff00000000ffffffff000000 = mask [false,false,false,true,true,true,true,false,false,false,false,true,true,true,true,false] by decide]
    apply step_eq _ _ _ _ _ (by simp)
    simp only [pick, pack, ite_true, Bool.false_eq_true, ite_false, show (0 : Byte).val = 0 by decide,
      Nat.zero_add, Nat.add_zero, Nat.mul_zero, Nat.mul_add, ← Nat.mul_assoc, Nat.reduceMul]
    omega
  rw [s2]
  have s3 : step (pack [0,0,0,0,0,0,0,h,g,f,e,d,c,b,a,p,o,n,m,l,k,j,i,0,0,0,0]) 0xffffffffffffffff00000000000000 340282366920938463463374607431768211455 =
      pack [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,p,o,n,m,l,k,j,i,h,g,f,e,d,c,b,a] := by
    rw [show 0xffffffffffffffff00000000000000 = mask [false,false,false,false,false,false,false,true,true,true,true,true,true,true,true,false] by decide]
    apply step_eq _ _ _ _ _ (by simp)
    simp only [pick, pack, ite_true, Bool.false_eq_true, ite_false, show (0 : Byte).val = 0 by decide,
      Nat.zero_add, Nat.add_zero, Nat.mul_zero, Nat.mul_add, ← Nat.mul_assoc, Nat.reduceMul]
    omega
  rw [s3]
  simp only [pack, show (0 : Byte).val = 0 by decide,
      Nat.zero_add, Nat.add_zero, Nat.mul_zero, Nat.mul_add, ← Nat.mul_assoc, Nat.reduceMul]
  omega

#print axioms permute

def R := 2^64
def inv := P - 2722258935367507787987227068238114324480

def reverse128 (x : Nat) :=
  let t := step x 0x00ff00ff00ff00ff00ff00ff00ff00ff 65535
  let u := step t 0x00ffff0000ffff0000ffff0000ffff00 4294967295
  let v := step u 0x00ffffffff00000000ffffffff000000 18446744073709551615
  let w := step v 0x00ffffffffffffffff00000000000000 340282366920938463463374607431768211455
  w * inv % P

theorem concat (xs ys : List Byte) :
    pack (xs ++ ys) = pack xs + 256^xs.length * pack ys := by
  induction xs with
  | nil => simp [pack]
  | cons x xs ih =>
    rw [List.cons_append, pack, ih, pack, List.length_cons, Nat.pow_succ, Nat.mul_add,
        Nat.add_assoc, ← Nat.mul_assoc 256 (256^xs.length), Nat.mul_comm 256 (256^xs.length)]

theorem reverse_pair (xs ys : List Byte) (hx : xs.length = 8) (hy : ys.length = 8) :
    reverse128 (pack xs + R * pack ys) =
      pack ys.reverse + R * pack xs.reverse := by
  have h0 : pack xs + R * pack ys = pack (xs ++ ys) := by
    rw [concat, hx]; rfl
  have h1 : pack ys.reverse + R * pack xs.reverse = pack (xs ++ ys).reverse := by
    rw [List.reverse_append, concat, List.length_reverse, hy]; rfl
  rw [h0, h1]
  generalize ht : xs ++ ys = l
  have hl : l.length = 16 := by rw [← ht, List.length_append, hx, hy]
  have hb : pack l.reverse < P := by
    have t := small l.reverse
    rw [List.length_reverse,hl] at t
    exact Nat.lt_trans t (by decide)
  obtain ⟨a,b,c,d,e,f,g,h,i,j,k,m,n,o,p,q,rfl⟩ :
      ∃ a b c d e f g h i j k m n o p q, l = [a,b,c,d,e,f,g,h,i,j,k,m,n,o,p,q] := by
    iterate 16
      obtain _ | ⟨x,l⟩ := l
      · simp at hl
      refine ⟨x, ?_⟩
    simp at hl
    simp [hl]
  dsimp only [reverse128]
  rw [permute, Nat.mul_assoc, ← Nat.mul_mod_mod,
    show 2^120 * inv % P = 1 by decide, Nat.mul_one]
  exact Nat.mod_eq_of_lt hb

-- Cover every u64, independent of any assumption on byte extraction in a host library.
theorem bytes (x : Nat) (hx : x < R) : ∃ xs, xs.length = 8 ∧ pack xs = x := by
  let byte := fun n : Nat => (⟨n%256, Nat.mod_lt n (by decide)⟩ : Byte)
  refine ⟨[byte x, byte (x/2^8), byte (x/2^16), byte (x/2^24),
    byte (x/2^32), byte (x/2^40), byte (x/2^48), byte (x/2^56)], rfl, ?_⟩
  simp only [pack, byte, Nat.mul_zero, Nat.add_zero]
  unfold R at hx
  omega

-- Model the emitted range checks and field equation, including arbitrary
-- quotient and remainder witnesses. The divmod hint is not trusted.
def accepts (v q r : Nat) :=
  q < 2^128 ∧ r < 2^128 ∧ (r + (2^128-R)) % P < 2^128 ∧
  v = ((q * R) % P + r) % P

theorem split (a b q r : Nat) (ha : a < R) (hb : b < R) :
    accepts (b + R * a) q r ↔ q = a ∧ r = b := by
  unfold accepts R P
  unfold R at ha hb
  constructor
  · rintro ⟨hq,hr,hc,he⟩
    rw [Nat.mod_eq_of_lt (by omega)] at hc
    rw [Nat.mod_eq_of_lt (by omega : q * 2^64 < _), Nat.mod_eq_of_lt (by omega)] at he
    omega
  · rintro ⟨rfl,rfl⟩
    refine ⟨by omega, by omega, ?_, ?_⟩
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt (by omega : q * 2^64 < _), Nat.mod_eq_of_lt (by omega)]
      omega

theorem one (xs : List Byte) (h : xs.length = 8) :
    reverse128 (pack xs) = R * pack xs.reverse := by
  have a := reverse_pair xs [0,0,0,0,0,0,0,0] h rfl
  simpa [pack] using a

theorem bound (xs : List Byte) (h : xs.length = 8) : pack xs.reverse < R := by
  have t := small xs.reverse
  rw [List.length_reverse,h] at t
  exact t

def original (x y : Nat) :=
  (reverse128 x / R, reverse128 x % R, reverse128 y / R, reverse128 y % R)

-- Full output relation for the paired program, with a and b in source order.
def result (x y a b : Nat) :=
  accepts (reverse128 ((x + (y * R % P)) % P)) a b

theorem paired (x y a b : Nat) (hx : x < R) (hy : y < R) :
    result x y a b ↔ original x y = (a,0,b,0) := by
  unfold result
  have hpack : (x + y * R % P) % P = x + R*y := by
    rw [Nat.add_mod_mod, Nat.mul_comm y, Nat.mod_eq_of_lt]
    unfold R P at *
    omega
  rw [hpack]
  obtain ⟨xs,sx,rfl⟩ := bytes x hx
  obtain ⟨ys,sy,rfl⟩ := bytes y hy
  rw [reverse_pair xs ys sx sy, split _ _ _ _ (bound xs sx) (bound ys sy)]
  unfold original
  rw [one xs sx, one ys sy]
  simp only [Nat.mul_div_cancel_left _ (show R > 0 by decide), Nat.mul_mod_right,
    Prod.mk.injEq, and_true, true_and]
  exact and_congr eq_comm eq_comm

theorem exists_unique (x y : Nat) (hx : x < R) (hy : y < R) :
    ∃ a b, result x y a b ∧ ∀ q r, result x y q r → q = a ∧ r = b := by
  refine ⟨reverse128 x / R, reverse128 y / R, ?_, ?_⟩
  · rw [paired _ _ _ _ hx hy]
    obtain ⟨xs,sx,rfl⟩ := bytes x hx
    obtain ⟨ys,sy,rfl⟩ := bytes y hy
    simp [original, one xs sx, one ys sy]
  · intro q r h
    have e := (paired _ _ _ _ hx hy).mp h
    simp only [original, Prod.mk.injEq] at e
    exact ⟨e.1.symm, e.2.2.1.symm⟩

#print axioms reverse_pair
#print axioms bytes
#print axioms split
#print axioms paired
#print axioms exists_unique
end Lanes
