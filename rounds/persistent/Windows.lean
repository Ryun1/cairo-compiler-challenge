/- Model immutable array windows over an append-only store. Values are
   abstract, so they can include the unknown-element marker. -/
namespace Windows
structure Window where
  id : Nat
  start : Nat
  stop : Nat

structure Store (α : Type) where
  count : Nat
  buf : Nat → List α

variable {α : Type}

def valid (s : Store α) (w : Window) : Prop :=
  w.id < s.count ∧ w.start ≤ w.stop ∧ w.stop ≤ (s.buf w.id).length

def read (s : Store α) (w : Window) : List α :=
  ((s.buf w.id).take w.stop).drop w.start

def fresh (s : Store α) (xs : List α) : Store α × Window :=
  (⟨s.count + 1, fun i => if i = s.count then xs else s.buf i⟩, ⟨s.count, 0, xs.length⟩)

def append (s : Store α) (w : Window) (x : α) : Store α × Window :=
  if w.stop = (s.buf w.id).length then
    (⟨s.count, fun i => if i = w.id then s.buf i ++ [x] else s.buf i⟩,
      {w with stop := w.stop + 1})
  else
    fresh s (read s w ++ [x])

variable {s : Store α} {w : Window}

theorem length (h : valid s w) : (read s w).length = w.stop - w.start := by
  simp [read, Nat.min_eq_left h.2.2]

theorem index (_h : valid s w) (i : Nat) :
    (read s w)[i]? = if i < w.stop - w.start then (s.buf w.id)[w.start + i]? else none := by
  have : w.start + i < w.stop ↔ i < w.stop - w.start := by omega
  simp [read, List.getElem?_drop, List.getElem?_take, this]

theorem fresh_value (s : Store α) (xs : List α) :
    valid (fresh s xs).1 (fresh s xs).2 ∧ read (fresh s xs).1 (fresh s xs).2 = xs := by
  simp [valid, read, fresh]

theorem fresh_preserves (h : valid s w) (xs : List α) :
    valid (fresh s xs).1 w ∧ read (fresh s xs).1 w = read s w := by
  have ne := Nat.ne_of_lt h.1
  simp [valid, read, fresh, ne, h.2.1, h.2.2, Nat.lt_succ_of_lt h.1]

theorem append_value (h : valid s w) (x : α) :
    valid (append s w x).1 (append s w x).2 ∧
    read (append s w x).1 (append s w x).2 = read s w ++ [x] := by
  unfold append
  split
  · rename_i head
    have le : w.start ≤ (s.buf w.id).length := Nat.le_trans h.2.1 h.2.2
    have full : (s.buf w.id ++ [x]).take ((s.buf w.id).length + 1) = s.buf w.id ++ [x] := by
      simpa using List.take_length (l := s.buf w.id ++ [x])
    simp [valid, read, h.1, head, full, List.drop_append_of_le_length le]
    omega
  · exact fresh_value _ _

theorem append_preserves (h : valid s w) (old : Window) (live : valid s old) (x : α) :
    valid (append s w x).1 old ∧ read (append s w x).1 old = read s old := by
  unfold append
  split
  · by_cases eq : old.id = w.id
    · have ht : old.stop ≤ (s.buf w.id).length := eq ▸ live.2.2
      have cnt : w.id < s.count := h.1
      simp [valid, read, eq, cnt, live.2.1, List.take_append_of_le_length ht]
      omega
    · simp [valid, read, eq, live.1, live.2.1, live.2.2]
  · exact fresh_preserves live _

theorem empty (h : valid s w) : read s w = [] ↔ w.start = w.stop := by
  rw [← List.length_eq_zero_iff, length h]
  have := h.2.1
  omega

theorem pop_front (h : valid s w) (hit : w.start < w.stop) :
    valid s {w with start := w.start + 1} ∧
    read s {w with start := w.start + 1} = (read s w).tail ∧
    (read s w).head? = (s.buf w.id)[w.start]? := by
  simp [valid, read, h.1, h.2.2, List.tail_drop, List.head?_drop, hit]
  exact hit

theorem pop_back (h : valid s w) (hit : w.start < w.stop) :
    valid s {w with stop := w.stop - 1} ∧
    read s {w with stop := w.stop - 1} = (read s w).dropLast ∧
    (read s w).getLast? = (s.buf w.id)[w.stop - 1]? := by
  have off : w.start + (w.stop - w.start - 1) = w.stop - 1 := by omega
  have last : w.stop - w.start - 1 < w.stop - w.start := by omega
  have bound : w.stop - 1 ≤ w.stop := by omega
  refine ⟨⟨h.1, (show w.start ≤ w.stop - 1 by omega), Nat.le_trans bound h.2.2⟩, ?_, ?_⟩
  · rw [List.dropLast_eq_take, length h]
    simp only [read, List.take_drop, off, List.take_take, Nat.min_eq_left bound]
  · rw [List.getLast?_eq_getElem?, length h, index h, ite_eq_left last, off]

#print axioms length
#print axioms index
#print axioms fresh_value
#print axioms fresh_preserves
#print axioms append_value
#print axioms append_preserves
#print axioms empty
#print axioms pop_front
#print axioms pop_back
end Windows
