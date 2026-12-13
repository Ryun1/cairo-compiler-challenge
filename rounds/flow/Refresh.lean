import Std

namespace Refresh

-- Model exact equality on the keys and bytes supplied by the client.
-- The Boolean records whether the text of the old slot was overwritten.
variable {K V : Type} [DecidableEq K] [DecidableEq V]

def reuse (old new : K × V) : (K × V) × Bool :=
  if old.2 = new.2 then (old, false) else ((old.1, new.2), true)

def validate (old new : List (K × V)) : List (K × V) :=
  if old.map Prod.fst = new.map Prod.fst then
    (List.zipWith reuse old new).map Prod.fst
  else new

omit [DecidableEq K] in
theorem accurate (old new : K × V) :
    (reuse old new).2 = false ↔ old.2 = new.2 := by
  unfold reuse
  split <;> simp_all

omit [DecidableEq K] in
theorem same_order (old new : List (K × V))
    (h : old.map Prod.fst = new.map Prod.fst) :
    (List.zipWith reuse old new).map Prod.fst = new := by
  induction old generalizing new with
  | nil => simpa using (List.map_eq_nil_iff.mp h.symm).symm
  | cons a tail ih =>
    cases new with
    | nil => simp at h
    | cons b rest =>
      simp only [List.map_cons, List.cons.injEq] at h
      have eq : (reuse a b).1 = b := by
        apply Prod.ext
        · unfold reuse
          split <;> exact h.1
        · unfold reuse
          split <;> simp_all
      simp [eq, ih rest h.2]

theorem refresh_correct (old new : List (K × V)) :
    validate old new = new := by
  unfold validate
  split
  · exact same_order _ _ (by assumption)
  · rfl

-- Reads must use the *current* fallback, even if no slot changed.
def read (files : List (K × V)) (disk : K → Option V) (key : K) :=
  (files.lookup key).or (disk key)

theorem reads_current (old new : List (K × V)) (disk : K → Option V) (key : K) :
    read (validate old new) disk key = read new disk key := by
  rw [refresh_correct]

#print axioms accurate
#print axioms refresh_correct
#print axioms reads_current

end Refresh
