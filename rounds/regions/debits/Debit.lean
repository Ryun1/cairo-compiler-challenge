-- Loaded after ../Region.lean, ../wide/{Wide,Guards}.lean and ../u256/Word.lean.
namespace Debit
open Region Wide Word

abbrev Leg := Nat × Nat
def value (v : Leg) : Nat := v.1 + R*v.2
def valid (v : Leg) : Prop := v.1 < R ∧ v.2 < R

def source (a : Leg) (xs : List Leg) := Subtotal.sequential (value a) (xs.map value)

-- A checked subtraction that fails cannot be rescued by appending
-- additional nonnegative debits. No statement may observe a prefix.
theorem first_error (a : Leg) (xs ys : List Leg) (err : source a xs = none) :
    source a (xs++ys) = none := by
  simp only [source,Subtotal.checked_sub,List.map_append,List.sum_append] at *
  split at err
  · contradiction
  · rw [ite_eq_right (by omega)]

theorem total (xs : List Leg) :
    (xs.map value).sum = (xs.map Prod.fst).sum + R * (xs.map Prod.snd).sum := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.map_cons,List.sum_cons,ih,value,Nat.mul_add]
    omega

-- Every prefix sum in each field stream is a mathematical sum.
def stream (xs : List Nat) := xs.foldl (fun a b => (a+b)%P) 0

theorem stream_bound (xs : List Nat) (safe : ∀ x ∈ xs, x < R) :
    xs.sum + xs.length ≤ R * xs.length := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have head := safe x (by simp)
    have tail := ih (fun v h => safe v (by simp [h]))
    simp only [List.sum_cons,List.length_cons,Nat.mul_succ]
    omega

theorem stream_exact (xs : List Nat) (bound : xs.sum < P) : stream xs = xs.sum := by
  have aux (ys : List Nat) (v : Nat) (h : v+ys.sum < P) :
      ys.foldl (fun a b => (a+b)%P) v = v+ys.sum := by
    induction ys generalizing v with
    | nil => simp
    | cons y ys ih =>
      simp only [List.sum_cons] at h
      rw [List.foldl_cons,Nat.mod_eq_of_lt (by omega),ih _ (by omega),List.sum_cons]
      omega
  simpa [stream] using aux xs 0 (by omega)

structure Plan (a : Leg) (xs : List Leg) : Prop where
  initial : valid a
  leaves : ∀ x ∈ xs, valid x
  cap : xs.length ≤ 256

variable {a : Leg} {xs : List Leg}

theorem bounds (ok : Plan a xs) :
    (xs.map Prod.fst).sum + xs.length ≤ R*xs.length ∧
    (xs.map Prod.snd).sum + xs.length ≤ R*xs.length ∧
    R*xs.length + R < P := by
  constructor
  · simpa using stream_bound (xs.map Prod.fst) (by
      intro x h
      obtain ⟨y,hy,rfl⟩ := List.mem_map.mp h
      exact (ok.leaves y hy).1)
  constructor
  · simpa using stream_bound (xs.map Prod.snd) (by
      intro x h
      obtain ⟨y,hy,rfl⟩ := List.mem_map.mp h
      exact (ok.leaves y hy).2)
  · exact Nat.lt_of_le_of_lt (Nat.add_le_add (Nat.mul_le_mul_left R ok.cap) (Nat.le_refl R))
      (by decide : R*256 + R < P)

def sub (x y : Nat) := (x+P-y)%P
def low (a : Leg) (xs : List Leg) :=
  sub ((a.1 + R*xs.length)%P) (stream (xs.map Prod.fst))
def high (a : Leg) (xs : List Leg) (q : Nat) :=
  sub ((a.2 + q)%P) ((stream (xs.map Prod.snd) + xs.length)%P)

theorem low_exact (ok : Plan a xs) :
    low a xs + (xs.map Prod.fst).sum = a.1 + R*xs.length ∧
    low a xs < P := by
  obtain ⟨h,_,cap⟩ := bounds ok
  have ha := ok.initial.1
  have bound : a.1 + R*xs.length < P := by omega
  unfold low sub
  rw [stream_exact _ (by omega),Nat.mod_eq_of_lt bound,
      Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
  omega

theorem carry (ok : Plan a xs) (q r : Nat) (ls : LowSplit (low a xs) q r) :
    q ≤ xs.length ∧ r < R ∧
    value a + R*(xs.map Prod.snd).sum + R*xs.length =
      (xs.map value).sum + R*(a.2+q) + r := by
  obtain ⟨e,small⟩ := low_exact ok
  obtain ⟨decomp,rem⟩ := (Word.low_exact _ _ _ small).mp ls
  have ha := ok.initial.1
  rw [total,Nat.mul_add]
  unfold value
  simp only [R,Nat.reducePow] at *
  omega

-- A negative mathematical high result T lies in [-nR,-1].
-- Its canonical encoding P+T is at least R. A nonnegative T
-- lies in [0,R-1]. The high split distinguishes the two exactly.
theorem upper (ok : Plan a xs) (q : Nat) (hq : q ≤ xs.length) (out : Option Nat) :
    Split (high a xs q) out ↔ out =
      if (xs.map Prod.snd).sum + xs.length ≤ a.2+q
      then some (a.2+q - ((xs.map Prod.snd).sum + xs.length)) else none := by
  obtain ⟨_,limit,cap⟩ := bounds ok
  have ha := ok.initial.2
  have u : a.2 + q < P := by omega
  have v : (xs.map Prod.snd).sum + xs.length < P := by omega
  unfold high sub
  rw [stream_exact _ (by omega),Nat.mod_eq_of_lt u, Nat.mod_eq_of_lt v]
  split
  · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega),
        Wide.split_spec _ (by omega),ite_eq_left (by omega)]
    rw [show a.2+q+P - ((xs.map Prod.snd).sum + xs.length) - P =
        a.2+q - ((xs.map Prod.snd).sum + xs.length) by omega]
  · rw [Nat.mod_eq_of_lt (by omega),Wide.split_spec _ (by omega),ite_eq_right (by omega)]

def run (a : Leg) (xs : List Leg) (out : Option Nat) : Prop :=
  ∃ q r hi, LowSplit (low a xs) q r ∧ Split (high a xs q) hi ∧
    out = hi.map (fun h => r+R*h)

theorem finish (ok : Plan a xs) (q r : Nat) (ls : LowSplit (low a xs) q r)
    (hi : Option Nat) (hs : Split (high a xs q) hi) :
    hi.map (fun h => r+R*h) = source a xs := by
  obtain ⟨hq,rem,e⟩ := carry ok _ _ ls
  rw [(upper ok q hq hi).mp hs,source,Subtotal.checked_sub]
  simp only [R,Nat.reducePow] at *
  split
  · rw [ite_eq_left (by omega),Option.map_some]
    congr 1
    omega
  · rw [ite_eq_right (by omega),Option.map_none]

-- Quantify over every hint satisfying the two Sierra split relations.
-- A matching execution always exists, including on an early failure.
theorem sound_complete (ok : Plan a xs) (out : Option Nat) :
    run a xs out ↔ out = source a xs := by
  constructor
  · rintro ⟨q,r,hi,ls,hs,e⟩
    exact e.trans (finish ok _ _ ls hi hs)
  · intro e
    let q := low a xs / R
    let r := low a xs % R
    have ls : LowSplit (low a xs) q r := Word.low_exists _ (low_exact ok).2
    have hq := (carry ok _ _ ls).1
    let hi := if (xs.map Prod.snd).sum + xs.length ≤ a.2+q
      then some (a.2+q - ((xs.map Prod.snd).sum + xs.length)) else none
    have hs := (upper ok q hq hi).mpr rfl
    exact ⟨q,r,hi,ls,hs,e.trans (finish ok _ _ ls hi hs).symm⟩

theorem continuation {α : Type} (failure : α) (success : Nat → α)
    (ok : Plan a xs) (out : Option Nat) (compiled : run a xs out) :
    resume failure success out = resume failure success (source a xs) := by
  rw [(sound_complete ok out).mp compiled]

#print axioms Debit.first_error
#print axioms Debit.stream_exact
#print axioms Debit.low_exact
#print axioms Debit.upper
#print axioms Debit.sound_complete
#print axioms Debit.continuation
end Debit
