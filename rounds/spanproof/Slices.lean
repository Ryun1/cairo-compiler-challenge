/- Local half-open window composition and the two array_slice CASM branch
   witnesses. The memory proof assumes a valid immutable array of nonzero
   element width, and the field proof assumes canonical representatives. -/
namespace Slices

def field := 2^251 + 17 * 2^192 + 1
def rc := 2^128

def delta (x y : Nat) : Nat := if y ≤ x then x - y else field + x - y

theorem accepted {x y : Nat} (hx : x < rc) (hy : y < rc) :
    delta x y < rc ↔ y ≤ x := by
  unfold delta
  unfold field rc at *
  split <;> omega

theorem cells {n a b k : Nat} (hn : n < 2^32) (ha : a < 2^32)
    (hb : b < 2^32) (hk : k < 2^15) :
    n * k + 1 < rc ∧ (a + b) * k < rc := by
  have top1 := Nat.mul_le_mul (Nat.le_of_lt hn) (Nat.le_of_lt hk)
  have sum : a + b ≤ 2^33 := by omega
  have top2 := Nat.mul_le_mul sum (Nat.le_of_lt hk)
  unfold rc
  omega

theorem branches {n a b k : Nat} (hn : n < 2^32) (ha : a < 2^32)
    (hb : b < 2^32) (hk : k < 2^15) (pos : 0 < k) :
    (delta (n*k) ((a+b)*k) < rc ↔ a+b ≤ n) ∧
    (delta ((a+b)*k) (n*k + 1) < rc ↔ n < a+b) := by
  obtain ⟨h, q⟩ := cells hn ha hb hk
  have p : n*k < rc := by omega
  have eq : (a+b)*k ≤ n*k ↔ a+b ≤ n :=
    ⟨fun lt => Nat.le_of_mul_le_mul_right lt pos, fun lt => Nat.mul_le_mul_right _ lt⟩
  rw [accepted p q, accepted q h]
  omega

def read (xs : List α) (lo hi : Nat) := (xs.take hi).drop lo

theorem length (xs : List α) {hi : Nat} (cap : hi ≤ xs.length) (lo : Nat) :
    (read xs lo hi).length = hi - lo := by simp [read, Nat.min_eq_left cap]

theorem bounds (xs : List α) {lo hi a b : Nat} (order : lo ≤ hi) (cap : hi ≤ xs.length) :
    a+b ≤ (read xs lo hi).length ↔ lo + a + b ≤ hi := by
  rw [length xs cap]
  omega

theorem visible (xs : List α) {lo hi a b : Nat} (hit : lo + a + b ≤ hi) :
    ((read xs lo hi).drop a).take b = read xs (lo + a) (lo + a + b) := by
  simp only [read, List.drop_drop, List.take_drop, List.take_take, Nat.min_eq_left hit]

theorem size (xs : List α) {lo hi a b : Nat} (cap : hi ≤ xs.length)
    (hit : lo + a + b ≤ hi) :
    (read xs (lo + a) (lo + a + b)).length = b := by
  rw [length xs (Nat.le_trans hit cap)]
  omega

theorem identity (xs : List α) : (xs.drop 0).take xs.length = xs := by simp

theorem exhausted (xs : List α) : (xs.drop 0).take 0 = [] := by simp

theorem payload (header data tail : List α) :
    ((header ++ data ++ tail).drop header.length).take data.length = data := by
  simp

theorem remainder (data tail : List α) :
    ((data ++ tail).drop data.length).take ((data ++ tail).length - data.length) = tail := by
  simp

theorem bad_length (xs : List α) (n : Nat) (large : 2^32 ≤ n) (actual : xs.length < 2^32) :
    ¬ n ≤ xs.length := by omega

#print axioms accepted
#print axioms cells
#print axioms branches
#print axioms length
#print axioms bounds
#print axioms visible
#print axioms size
#print axioms identity
#print axioms exhausted
#print axioms payload
#print axioms remainder
#print axioms bad_length
end Slices
