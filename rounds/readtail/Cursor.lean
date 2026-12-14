/- Interpret the original and forwarded immutable projection over the
   same symbolic number of elements. A branch packet records whether
   each individual read, checked subtraction and slice succeeded. -/
namespace Cursor
open Projection Replay Bridge Sparse Window
open Cell

def source {α β : Type} (fields : List Nat) (xs : List α)
    (guard : Nat → Nat → Bool) (missing underflow : β)
    (consume : List α → List α → β) : β :=
  let n := needed fields
  match gather xs fields with
  | none => missing
  | some values =>
    if guard xs.length n then consume values ((xs.drop n).take (xs.length - n))
    else underflow

def target {α β : Type} (fields : List Nat) (xs : List α)
    (guard : Nat → Nat → Bool) (missing underflow : β)
    (consume : List α → List α → β) : β :=
  let n := needed fields
  match Projection.read xs fields with
  | none => missing
  | some values =>
    if guard xs.length n then consume values (xs.drop n)
    else underflow

/- Even a guard chosen adversarially occurs on both sides.
   No assumption about the compiler's 32-bit invariant is needed. -/
theorem sameCursor {α β : Type} (fields : List Nat) (xs : List α)
    (guard : Nat → Nat → Bool) (missing underflow : β)
    (consume : List α → List α → β) :
    source fields xs guard missing underflow consume =
      target fields xs guard missing underflow consume := by
  unfold source target
  simp only [Projection.same]
  have eq : (xs.drop (needed fields)).take (xs.length - needed fields) = xs.drop (needed fields) :=
    List.take_of_length_le (by simp)
  rw [eq]

theorem sameEnd (size count n : Nat) (fits : n ≤ count) :
    size*n + size*(count-n) = size*count := by
  rw [←Nat.mul_add, Nat.add_sub_of_le fits]

theorem overlap : [10,11,12,13,14].drop 4 ≠ [10,11,12,13,14].drop 2 := by decide

/- The expression a*N+b means N elements here. Sparse used N*size
   cells instead. Scaling a by size embeds its checks without changing
   the set of admissible witnesses. -/
def expand (size : Int) : Cell → Cell
  | val a b => val (a*size) b
  | x => x

def vet (count size : Int) (r : Result) : Prop :=
  (match r.nonempty with
    | none => True
    | some b => ((count*size)%P ≠ 0 ↔ b = true)) ∧
  ∀ x ∈ r.checks, checkCell count x

def append (size : Int) (r : Result) (tail data : List Cell) : Result :=
  ⟨r.nonempty,r.checks.map (expand size) ++ tail,data⟩

theorem checkExpand (count size : Int) (x : Cell) :
    checkCell count (expand size x) ↔ checkCell (count*size) x := by
  cases x <;> simp [expand,checkCell,Int.mul_assoc,Int.mul_comm size count]

theorem domain (count size : Int) (r : Result) (tail data : List Cell) :
    vet count size (append size r tail data) ↔
      feasible (count*size) r ∧ ∀ x ∈ tail, checkCell count x := by
  simp [vet,append,feasible,or_imp,forall_and,checkExpand,and_assoc]

inductive End where
  | miss
  | subFail
  | sliceFail
  | hit
  deriving DecidableEq, Repr

def extra (n : Int) (grouped : Bool) : End → List Cell
  | .miss => []
  | .subFail => [val 1 (R-n)]
  | .sliceFail => [val 1 (-n), val 0 (-1)]
  | .hit => [val 1 (-n)] ++ if grouped then [] else [val 0 0]

theorem feasibleHits (count n : Int) (grouped : Bool) (fits : 0 ≤ n ∧ n ≤ count ∧ count < R) :
    ∀ x ∈ extra n grouped .hit, checkCell count x := by
  have valid : (count + -n)%P < R := by
    rw [Int.emod_eq_of_lt] <;> (try unfold P at *) <;> unfold R at * <;> omega
  cases grouped <;> simp [extra,checkCell,P,R] at * <;> exact valid

theorem badOverflow (count n : Int) (grouped : Bool) (fits : 0 ≤ n ∧ n ≤ count ∧ count < R) :
    ¬∀ x ∈ extra n grouped .subFail, checkCell count x := by
  simp only [extra,List.forall_mem_singleton,checkCell,Int.one_mul]
  rw [Int.emod_eq_of_lt] <;> (try unfold P at *) <;> unfold R at * <;> omega

theorem badSlice (count n : Int) (grouped : Bool) :
    ¬∀ x ∈ extra n grouped .sliceFail, checkCell count x := by
  intro h
  have hh := h (.val 0 (-1)) (by simp [extra])
  simp [checkCell,P,R] at hh

theorem hitDomain (count size : Nat) (fields : List Nat) (data : List Cell)
    (s : 0 < size) (a : 0 < needed fields)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    (vet count size (append size (sourceResult fields size fields.length)
        (extra (needed fields) false .hit) data) ↔
     vet count size (append size (targetResult fields size true)
        (extra (needed fields) true .hit) data)) ∧
    (vet count size (append size (targetResult fields size true)
        (extra (needed fields) true .hit) data) ↔ needed fields ≤ count) := by
  have h := (allHit count size fields s a small fit).left
  simp only [domain,h,targetHit count size fields s a small fit]
  have le : (count : Int) < R := by
    have := Nat.le_mul_of_pos_right count s
    exact Int.lt_of_le_of_lt (by exact_mod_cast this) fit
  by_cases ready : needed fields ≤ count
  · simp [ready]
    have old := feasibleHits count (needed fields) false (by omega)
    have new := feasibleHits count (needed fields) true (by omega)
    exact ⟨⟨fun _ => new, fun _ => old⟩, new⟩
  · simp [ready]

theorem missDomain (count size : Nat) (fields : List Nat) (data : List Cell)
    (s : 0 < size) (a : 0 < needed fields)
    (distinct : ∀ k, ∀ h : k < fields.length, fields[k] ∉ fields.take k)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    (∃ k, k < fields.length ∧
      vet count size (append size (sourceResult fields size k) [] data) ∧
      (sourceResult fields size k).value = (targetResult fields size false).value) ↔
        vet count size (append size (targetResult fields size false) [] data) := by
  simpa [domain] using allMiss count size fields s a distinct small fit

#print axioms sameCursor
#print axioms sameEnd
#print axioms overlap
#print axioms checkExpand
#print axioms domain
#print axioms feasibleHits
#print axioms badOverflow
#print axioms badSlice
#print axioms hitDomain
#print axioms missDomain
end Cursor
