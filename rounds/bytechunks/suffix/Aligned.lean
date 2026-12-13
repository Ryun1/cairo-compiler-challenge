-- Append to the previous round's Bytes.lean. The only imported facts
-- about short_word are the proven digit expansion and its injectivity.
namespace Bytes

theorem suffix_correct (x y n : Nat) (hn : n ≤ 31) :
    load x n = load y n ↔ digits x n = digits y n := by
  constructor
  · intro h
    have s := iterator x n hn
    rw [h, iterator y n hn] at s
    exact (Prod.mk.inj s).1.symm
  · intro eq
    have h := chunk_injective x y n eq
    unfold load marked
    split
    · rw [h]
    · have scale' : H * 256^(n-16) = 256^n := by
        unfold H
        rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : 16 ≤ n)]
      have hi := congrArg (fun z => z/H) h
      have lo := congrArg (fun z => z%H) h
      rw [← scale', Nat.mod_mul_right_div_self, Nat.mod_mul_right_div_self] at hi
      have hd : H ∣ 256^n := ⟨_, scale'.symm⟩
      rw [Nat.mod_mod_of_dvd x hd, Nat.mod_mod_of_dvd y hd] at lo
      rw [hi, lo]

theorem same_layout (a b p q k : Nat)
    (hp : p < 31) (hq : q < 31) (ha : k ≤ 31*a + p) (hb : k ≤ 31*b + q)
    (len : 31*a+p-k = 31*b+q-k) : a = b ∧ p = q := by
  omega

theorem concat_length (xs : List Nat) : (concat xs).length = 31*xs.length := by
  induction xs <;> simp_all [concat,width] <;> omega

def words (xs ys : List Nat) (x y n : Nat) : Prop :=
  if x = y then xs = ys else load x n = load y n ∧ xs = ys

theorem raw_or_normalized (xs ys : List Nat) (x y n : Nat)
    (hx : ∀ w ∈ xs, w < 256^31) (hy : ∀ w ∈ ys, w < 256^31)
    (hn : n < 31) (len : xs.length = ys.length) :
    words xs ys x y n ↔ concat xs ++ digits x n = concat ys ++ digits y n := by
  have w : concat xs = concat ys ↔ xs = ys := by
    simpa using aligned xs ys [] hx hy
  have t := suffix_correct x y n (by omega)
  unfold words
  split
  · subst y
    exact (aligned xs ys (digits x n) hx hy).symm
  · constructor
    · exact fun h => by rw [w.mpr h.2, t.mp h.1]
    · intro e
      obtain ⟨left,right⟩ := List.append_inj e (by rw [concat_length,concat_length,len])
      exact ⟨t.mpr right,w.mp left⟩

-- k may lie inside the remainder. Even on a single partial word the
-- visible bytes are exactly the least significant n-k, in big-endian order.
def visible (xs : List Nat) (x n k : Nat) : List Nat :=
  if k = 0 then concat xs ++ digits x n else
    match xs with
    | [] => digits x (n-k)
    | u::us => digits u (31-k) ++ (concat us ++ digits x n)

def cmp (xs ys : List Nat) (x y n k : Nat) : Prop :=
  if k = 0 then words xs ys x y n else
    match xs,ys with
    | [],_ => k ≤ n ∧ load x (n-k) = load y (n-k)
    | _::_,[] => False
    | u::us,v::vs => load u (31-k) = load v (31-k) ∧ words us vs x y n

theorem visible_length (xs : List Nat) (x n k : Nat) (hk : k < 31) :
    (visible xs x n k).length = 31*xs.length+n-k := by
  unfold visible
  split
  · rw [List.length_append, concat_length, width]
    omega
  · cases xs <;> simp [width,concat_length] <;> omega

theorem shifted_comparison (xs ys : List Nat) (x y p q k : Nat)
    (hx : ∀ w ∈ xs, w < 256^31) (hy : ∀ w ∈ ys, w < 256^31)
    (hp : p < 31) (hq : q < 31) (hk : k < 31)
    (ha : k ≤ 31*xs.length+p) (hb : k ≤ 31*ys.length+q)
    (len : 31*xs.length+p-k = 31*ys.length+q-k) :
    cmp xs ys x y p k ↔ visible xs x p k = visible ys y q k := by
  obtain ⟨l,e⟩ := same_layout _ _ _ _ _ hp hq ha hb len
  subst q
  by_cases z : k = 0
  · simpa only [cmp, visible, ite_eq_left z] using raw_or_normalized xs ys x y p hx hy hp l
  simp only [cmp, visible, ite_eq_right z]
  cases xs with
  | nil =>
    cases ys with
    | cons => simp at l
    | nil =>
      have h : k ≤ p := by simpa using ha
      simpa only [h, true_and] using suffix_correct x y (p-k) (by omega)
  | cons u us =>
    cases ys with
    | nil => simp at l
    | cons v vs =>
      have front := suffix_correct u v (31-k) (by omega)
      have rest := raw_or_normalized us vs x y p
        (fun w hw => hx w (by simp [hw])) (fun w hw => hy w (by simp [hw]))
        hp (by simpa using l)
      constructor
      · intro h
        simp only [front.mp h.1,rest.mp h.2]
      · intro h
        obtain ⟨a,b⟩ := List.append_inj h (by rw [width,width])
        exact ⟨front.mpr a,rest.mpr b⟩

theorem digits_drop (x n k : Nat) :
    (digits x n).drop k = digits x (n-k) := by
  induction k generalizing n with
  | zero => simp
  | succ k ih =>
    cases n with
    | zero => simp [digits]
    | succ n => simp only [digits, List.drop_succ_cons, Nat.succ_sub_succ_eq_sub, ih]

theorem visible_view (xs : List Nat) (x n k : Nat) (hk : k < 31) :
    visible xs x n k = (concat xs ++ digits x n).drop k := by
  unfold visible
  split
  · subst k
    simp
  · cases xs with
    | nil => simp [concat,digits_drop]
    | cons u us =>
      rw [concat,List.append_assoc,List.drop_append_of_le_length (by rw [width]; omega),
          digits_drop]

-- Once both public checked lengths have returned, the entire dispatch
-- agrees with equality of the visible byte lists. Different start offsets
-- still use the byte iterator, represented here by visible.
def compareViews (xs ys : List Nat) (x y p q k l : Nat) : Prop :=
  if 31*xs.length+p-k = 31*ys.length+q-l then
    if k = l then cmp xs ys x y p k
    else visible xs x p k = visible ys y q l
  else False

theorem dispatch (xs ys : List Nat) (x y p q k l : Nat)
    (hx : ∀ w ∈ xs, w < 256^31) (hy : ∀ w ∈ ys, w < 256^31)
    (hp : p < 31) (hq : q < 31) (hk : k < 31) (hl : l < 31)
    (ha : k ≤ 31*xs.length+p) (hb : l ≤ 31*ys.length+q) :
    compareViews xs ys x y p q k l ↔
    (concat xs ++ digits x p).drop k = (concat ys ++ digits y q).drop l := by
  rw [← visible_view xs x p k hk, ← visible_view ys y q l hl]
  unfold compareViews
  split
  · rename_i h
    split
    · subst l
      exact shifted_comparison xs ys x y p q k hx hy hp hq hk ha hb h
    · rfl
  · rename_i h
    refine ⟨False.elim, fun eq => h ?_⟩
    rw [← visible_length xs x p k hk, ← visible_length ys y q l hl, eq]

#print axioms dispatch
#print axioms suffix_correct
#print axioms same_layout
#print axioms raw_or_normalized
#print axioms visible_length
#print axioms shifted_comparison
end Bytes

namespace Bytes
-- The non-meter hints of the dispatch and the checked difference are
-- witnesses, not hypotheses. A span of a single-cell element has at
-- most 2^32-1 elements. Each successful length fits exactly in a u32.
abbrev U : Nat := 2^32

def delta (a b : Nat) := (a+P-b)%P

theorem sub_guards (a b : Nat) (ha : a < 31*U) (hb : b < 31) :
    (delta a b < H ↔ b ≤ a) ∧
    ((delta a b + H)%P < H ↔ a < b) ∧
    (b ≤ a → delta a b = a-b) := by
  unfold delta H P U at *
  omega

theorem length_guards (n p k : Nat)
    (hn : n < U) (hp : p < 31) (hk : k < 31) :
    let a := 31*n+p
    let x := delta a k
    ((x < H ∧ (x + (H-U))%P < H) ↔ k ≤ a ∧ a-k < U) ∧
    ((x + H)%P < H ↔ a < k) ∧
    (delta x U < H ↔ k ≤ a ∧ U ≤ a-k) ∧
    (k ≤ a → x = a-k) := by
  dsimp only
  unfold delta H P U at *
  omega

#print axioms sub_guards
#print axioms length_guards
end Bytes
