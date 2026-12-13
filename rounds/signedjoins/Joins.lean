-- Load after ../signed/Signed.lean.
namespace Signed

def hull (a b : Range) : Range := ⟨min a.lo b.lo, max a.hi b.hi⟩

def merge (first : Range) (others : List Range) := others.foldl hull first

-- All branch values are admitted, even if their signed representations
-- differ in width or if a branch is a literal.
theorem cover (a : Range) (xs : List Range) (x : Int)
    (edge : ∃ r ∈ a::xs, inside r x) : inside (merge a xs) x := by
  induction xs generalizing a with
  | nil =>
    simpa [merge] using edge
  | cons b xs ih =>
    change inside (merge (hull a b) xs) x
    apply ih
    obtain ⟨r,member,hr⟩ := edge
    simp only [List.mem_cons] at member
    rcases member with h | h | h
    · subst r
      refine ⟨_,List.mem_cons_self,?_⟩
      simp only [inside,hull] at *
      omega
    · subst r
      refine ⟨_,List.mem_cons_self,?_⟩
      simp only [inside,hull] at *
      omega
    · exact ⟨r,List.mem_cons_of_mem _ h,hr⟩

-- The selected representation is contained in every other interval
-- that contains all incoming intervals.
theorem smallest (a : Range) (xs : List Range) (t : Range)
    (ok : ∀ r ∈ a::xs, subset r t) : subset (merge a xs) t := by
  induction xs generalizing a with
  | nil => exact ok a (by simp)
  | cons b xs ih =>
    change subset (merge (hull a b) xs) t
    apply ih
    intro r mem
    rcases List.mem_cons.mp mem with h | h
    · subst r
      have ha:=ok a (by simp)
      have hb:=ok b (by simp)
      simp only [subset,hull] at *
      omega
    · exact ok r (by simp [h])

#print axioms Signed.cover
#print axioms Signed.smallest
end Signed
