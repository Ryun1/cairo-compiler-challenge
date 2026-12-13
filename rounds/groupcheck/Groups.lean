import Std

namespace Checked.Groups

-- The state may include memory, external state and completed effects.
-- An event describes one body invocation, including its ordered effects.
-- The relation is shared across executions. It need not be deterministic.
inductive End (S R : Type) where
  | next (s : S)
  | stop (result : R)

abbrev Body (S E R : Type) := S → E → End S R → Prop

inductive Run (body : Body S E R) : S → List E → R → Prop
  | done : body s e (.stop r) → Run body s [e] r
  | step : body s e (.next t) → Run body t rest r → Run body s (e::rest) r

-- Consume at most the available slots, carrying an exact continuation
-- only when the entire group completed without stopping.
inductive Segment (body : Body S E R) : Nat → S → List E → End S R → Prop
  | empty : Segment body 0 s [] (.next s)
  | stop : body s e (.stop r) → Segment body (k+1) s [e] (.stop r)
  | step : body s e (.next t) → Segment body k t rest z → Segment body (k+1) s (e::rest) z

inductive Packed (body : Body S E R) (k : Nat) : S → List (List E) → R → Prop
  | last : Segment body k s events (.stop r) → Packed body k s [events] r
  | more : Segment body k s events (.next t) →
      Packed body k t rest r → Packed body k s (events::rest) r

variable {S E R : Type} {body : Body S E R} {k : Nat} {s : S} {r : R}

theorem geometry {events : List E} {z : End S R} (h : Segment body k s events z) :
    match z with
    | .next _ => events.length = k
    | .stop _ => 0 < events.length ∧ events.length ≤ k := by
  induction h with
  | empty => rfl
  | stop => simp
  | @step _ _ _ _ _ z _ _ ih =>
    cases z <;> simp only [List.length_cons] at * <;> omega

theorem split_run (k : Nat) {all : List E} (run : Run body s all r) :
    Segment body k s all (.stop r) ∨
    ∃ first rest t, all = first++rest ∧
      Segment body k s first (.next t) ∧ Run body t rest r := by
  induction k generalizing s all with
  | zero => exact .inr ⟨[],_,_,rfl,.empty,run⟩
  | succ k ih =>
    cases run with
    | done h => exact .inl (.stop h)
    | step h tail =>
      rcases ih tail with stop|⟨first,rest,t,rfl,seg,next⟩
      · exact .inl (.step h stop)
      · exact .inr ⟨_::first,rest,t,rfl,.step h seg,next⟩

theorem pack (hk : 0<k) (fuel : Nat) {all : List E} (run : Run body s all r)
    (bound : all.length ≤ fuel) :
    ∃ blocks, Packed body k s blocks r ∧ blocks.flatten = all := by
  induction fuel generalizing s all with
  | zero => cases run <;> simp at bound
  | succ n ih =>
    rcases split_run k run with stop|⟨first,rest,t,eq,seg,next⟩
    · exact ⟨[all],.last stop,by simp⟩
    · have len : first.length = k := geometry seg
      rw [eq,List.length_append,len] at bound
      obtain ⟨blocks,h,flat⟩ := ih next (by omega)
      exact ⟨first::blocks,.more seg h,by simp [flat,eq]⟩

theorem combine {events : List E} {z : End S R} (h : Segment body k s events z)
    {rest : List E} (cont : match z with
      | .stop y => r = y ∧ rest = []
      | .next t => Run body t rest r) :
    Run body s (events++rest) r := by
  induction h with
  | empty => exact cont
  | stop h =>
    obtain ⟨rfl,rfl⟩ := cont
    exact .done h
  | @step _ _ _ _ _ z h _ ih => cases z <;> exact .step h (ih cont)

theorem unpack {bs : List (List E)} (h : Packed body k s bs r) : Run body s bs.flatten r := by
  induction h with
  | last seg => exact combine seg ⟨rfl,rfl⟩
  | more seg _ ih => exact combine seg ih

theorem equivalent (hk : 0<k) (body : Body S E R) (s : S) (events : List E) (r : R) :
    Run body s events r ↔
      ∃ blocks, Packed body k s blocks r ∧ blocks.flatten = events := by
  refine ⟨fun h => pack hk _ h (Nat.le_refl _),?_⟩
  rintro ⟨blocks,h,rfl⟩
  exact unpack h

-- Exactly one payment for each full group and one for the potentially
-- short final group, including a first-iteration error or return.
theorem payments {bs : List (List E)} (h : Packed body k s bs r) :
    0 < bs.length ∧ (bs.length-1)*k < bs.flatten.length ∧
      bs.flatten.length ≤ bs.length*k := by
  induction h with
  | last seg =>
    have size : 0 < _ ∧ _ ≤ k := geometry seg
    simpa using size
  | @more _ first _ rest _ seg _ ih =>
    have size : first.length=k := geometry seg
    have eq : rest.length*k = (rest.length-1)*k + k := by
      rw [← Nat.succ_mul, Nat.succ_eq_add_one, Nat.sub_add_cancel ih.1]
    simp only [List.length_cons,List.flatten_cons,List.length_append,size,Nat.succ_sub_one,Nat.succ_mul]
    omega

#print axioms equivalent
#print axioms payments
end Checked.Groups
