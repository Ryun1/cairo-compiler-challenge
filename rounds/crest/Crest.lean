-- After Signed, Drift and Envelope. A false movement is a correction.
-- Its failure continuation may be completely unrelated to the others.
namespace Crest
open Signed
structure Move where
  same : Bool
  value : Int
  lower : Int
  bounded : lower ≤ value
  correction : same = false → value ≤ 0

def offset (s : List Move) := (s.map Move.value).sum
def floorSum (s : List Move) := (s.map Move.lower).sum

theorem bounds (s : List Move) : floorSum s ≤ offset s := by
  induction s with
  | nil => simp [floorSum,offset]
  | cons m ms ih =>
    have h := m.bounded
    simp [floorSum,offset] at ih ⊢
    omega

-- Minimum over a suffix is the final lower-bound scan minus
-- the prefix scan. This works even when actual inputs are correlated.
def certified (s : List Move) :=
  ∀ a b, a ++ b = s → 0 ≤ floorSum a ∧ floorSum a ≤ floorSum s

theorem endpoints (s : List Move) (h : certified s)
    (a b : List Move) (e : a ++ b = s) :
    0 ≤ offset a ∧ offset a ≤ offset s := by
  specialize h a b e
  have ha := bounds a
  have hb := bounds b
  subst s
  simp [floorSum,offset,List.sum_append] at *
  omega

-- Mark the handler as well as the direction. The handler for a failed
-- correction may differ even when the arithmetic outcome has the same sign.
inductive Result where
  | value (n : Int)
  | fault (same : Bool) (direction : Outcome)

def tag (same : Bool) (v : Outcome) := match v with
  | .value n => Result.value n
  | e => Result.fault same e

def eval (op : Op) (r : Range) (x : Int) : List Move → Result
  | [] => .value x
  | m :: xs => match checked r (run op x m.value) with
    | .value v => eval op r v xs
    | e => .fault m.same e

theorem cannotFail (op : Op) (r : Range) (x p n : Int)
    (start : inside r x) (prior : inside r (run op x p))
    (forward : 0 ≤ n) (back : n ≤ p) : inside r (run op x n) := by
  cases op <;> simp [inside,run] at * <;> omega

theorem atPrefix (op : Op) (r : Range) (x : Int) (s : List Move)
    (start : inside r x) (safe : certified s)
    (xs pre : List Move) (e : pre ++ xs = s)
    (prior : inside r (run op x (offset pre))) :
    eval op r (run op x (offset pre)) xs = tag true (checked r (run op x (offset s))) := by
  induction xs generalizing pre with
  | nil =>
    simp only [List.append_nil] at e
    subst pre
    simp [eval,tag,checked,Int.not_lt.mpr prior.1,Int.not_lt.mpr prior.2]
  | cons a xs ih =>
    let next := pre ++ [a]
    have eq : next ++ xs = s := by simp [next,e]
    have hn : offset next = offset pre + a.value := by simp [offset,next]
    have add : run op (run op x (offset pre)) a.value = run op x (offset next) := by
      rw [hn,Envelope.combine]
    have ha := endpoints s safe next xs eq
    rw [eval,add]
    by_cases ok : inside r (run op x (offset next))
    · rw [show checked r (run op x (offset next)) = .value (run op x (offset next)) by
            simp [checked,Int.not_lt.mpr ok.1,Int.not_lt.mpr ok.2]]
      exact ih next eq ok
    · have same : a.same = true := by
        cases h : a.same with
        | true => rfl
        | false =>
          have neg := a.correction h
          exact False.elim (ok (cannotFail op r x (offset pre) (offset next) start prior ha.1 (by omega)))
      have f := Envelope.fault op r x (offset next) (offset s) start (.inl ha) ok
      rw [← f, same]
      unfold inside at ok
      by_cases low : run op x (offset next) < r.lo
      · simp [checked,low,tag]
      · have high : run op x (offset next) > r.hi := by omega
        simp [checked,low,high,tag]

theorem fuse (op : Op) (r : Range) (x : Int) (s : List Move)
    (start : inside r x) (safe : certified s) :
    eval op r x s = tag true (checked r (run op x (offset s))) := by
  have h := atPrefix op r x s start safe s [] (by simp)
    (by cases op <;> simpa [run,offset] using start)
  cases op <;> simpa [run,offset] using h

-- A successful segment can feed any continuation, including another
-- certified segment. Failure rolls out with its original handler tag.
def bind (r : Result) (k : Int → Result) := match r with
  | .value n => k n
  | .fault b d => Result.fault b d

theorem compose (op : Op) (r : Range) (x : Int) (s : List Move)
    (start : inside r x) (safe : certified s) (k : Int → Result) :
    bind (eval op r x s) k = bind (tag true (checked r (run op x (offset s)))) k := by
  rw [fuse op r x s start safe]

#print axioms endpoints
#print axioms cannotFail
#print axioms fuse
#print axioms compose
end Crest
