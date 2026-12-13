namespace Checked.Reduction
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

-- Pointer-distance semantics for one-cell pop_front. Completion
-- records only the number of successful pops before exhaustion.
def distance (s e : Nat) := (e+P-s)%P

inductive Complete (e : Nat) : Nat → Nat → Prop
  | stop : Complete e e 0
  | pop : s ≠ e → Complete e ((s+1)%P) n → Complete e s (n+1)

theorem unique (e s m n : Nat) (a : Complete e s m) (b : Complete e s n) : m = n := by
  induction a generalizing n with
  | stop =>
    cases b with
    | stop => rfl
    | pop h _ => exact False.elim (h rfl)
  | pop ne _ ih =>
    cases b with
    | stop => exact False.elim (ne rfl)
    | pop _ tail => exact congrArg Nat.succ (ih _ tail)

theorem advances (e s n : Nat) (hs : s < P) (hn : n < P) (span : (s+n)%P=e) :
    Complete e s n := by
  induction n generalizing s with
  | zero =>
    rw [Nat.add_zero,Nat.mod_eq_of_lt hs] at span
    rw [span]
    exact .stop
  | succ n ih =>
    have ne : s ≠ e := by
      by_cases overflow : s+n.succ < P
      · rw [Nat.mod_eq_of_lt overflow] at span
        omega
      · rw [Nat.mod_eq_sub_mod (by omega : P ≤ s+n.succ),
            Nat.mod_eq_of_lt (by omega : s+n.succ-P<P)] at span
        omega
    refine .pop ne (ih _ (Nat.mod_lt _ (by decide)) (by omega) ?_)
    rw [Nat.mod_add_mod,show s+1+n=s+n.succ by omega]
    exact span

theorem length_iff (s e n : Nat) (hs : s < P) (he : e < P) :
    Complete e s n ↔ n = distance s e := by
  have span : (s+distance s e)%P=e := by
    unfold distance
    rw [Nat.add_mod_mod,show s+(e+P-s)=e+P by omega,Nat.add_mod_right,Nat.mod_eq_of_lt he]
  have done := advances _ _ _ hs (Nat.mod_lt _ (by decide)) span
  exact ⟨fun h => unique _ _ _ _ h done,fun h => h.symm ▸ done⟩

-- The models expose only the final result or one fixed panic. The
-- checked version stops as soon as an overflowing prefix is seen.
def source (limit : Nat) (acc : Nat) : List Nat → Option Nat
  | [] => some acc
  | v::vs => if acc+v < limit then source limit (acc+v) vs else none

def field (acc : Nat) : List Nat → Nat
  | [] => acc
  | v::vs => field ((acc+v)%P) vs

def final (limit acc : Nat) (xs : List Nat) :=
  let r := field acc xs
  if r < limit then some r else none

theorem source_spec (limit acc : Nat) (xs : List Nat) (ha : acc < limit) :
    source limit acc xs =
      if acc+xs.sum < limit then some (acc+xs.sum) else none := by
  induction xs generalizing acc with
  | nil => simp [source,ha]
  | cons x xs ih =>
    rw [source,List.sum_cons,← Nat.add_assoc]
    by_cases h : acc+x < limit
    · rw [ite_eq_left h,ih _ h]
    · rw [ite_eq_right h,ite_eq_right (by omega : ¬acc+x+xs.sum < limit)]

theorem field_spec (acc : Nat) (xs : List Nat) (h : acc+xs.sum<P) :
    field acc xs = acc+xs.sum := by
  induction xs generalizing acc with
  | nil => simp [field]
  | cons x xs ih =>
    rw [List.sum_cons,← Nat.add_assoc] at h ⊢
    rw [field,Nat.mod_eq_of_lt (by omega : acc+x<P),ih _ h]

theorem bound (xs : List Nat) (h : ∀ v ∈ xs, v < W) : xs.sum ≤ W*xs.length := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.forall_mem_cons] at h
    have := ih h.2
    rw [List.sum_cons,List.length_cons,Nat.mul_add,Nat.mul_one]
    omega

theorem safe (acc : Nat) (xs : List Nat) (ha : acc<W)
    (hx : ∀ v ∈ xs, v<W) (len : xs.length < cap) :
    acc+xs.sum < 2^192 ∧ acc+xs.sum < P := by
  have h₁ := bound xs hx
  have h₂ := Nat.mul_le_mul_left W (show xs.length+1 ≤ cap from len)
  rw [Nat.mul_add,Nat.mul_one] at h₂
  have eq : W*cap = 2^192 := by decide
  have lim : 2^192<P := by decide
  omega

theorem width_le (t : Nat) (h : width t) : t ≤ W := by
  unfold width small at h
  have : cap<W := by decide
  omega

theorem delay (t acc : Nat) (xs : List Nat) (ht : width t) (ha : acc<t)
    (hx : ∀ v ∈ xs, v<t) (len : xs.length < cap) :
    field acc xs = acc+xs.sum ∧ final t acc xs = source t acc xs ∧
    ∀ f, permits t (field acc xs) f →
      (if f = 0 then none else some (field acc xs)) = source t acc xs := by
  have hw := width_le t ht
  have hc := safe acc xs (by omega) (fun v h => Nat.lt_of_lt_of_le (hx v h) hw) len
  have exactSum := field_spec _ _ hc.2
  unfold final
  rw [exactSum,source_spec _ _ _ ha]
  refine ⟨rfl,rfl,?_⟩
  intro f ok
  rw [admissible _ _ _ ht hc.2] at ok
  split <;> split <;> first | rfl | omega

-- The guard can run before a copied loop. For rejected lengths use
-- the checked version, with no global bound on the original length.
def guarded (limit acc flag : Nat) (xs : List Nat) :=
  if flag = 0 then source limit acc xs else final limit acc xs

theorem guarded_eq (s e t acc f : Nat) (xs : List Nat)
    (hs : s<P) (he : e<P) (pop : Complete e s xs.length)
    (ht : width t) (ha : acc<t) (hx : ∀ v ∈ xs, v<t)
    (verified : permits cap (distance s e) f) :
    guarded t acc f xs = source t acc xs := by
  have capOK : width cap := by left; exact ⟨by decide,Nat.le_refl _⟩
  have h := (admissible cap (distance s e) f capOK (Nat.mod_lt _ (by decide))).mp verified
  have length := (length_iff _ _ _ hs he).mp pop
  unfold guarded
  split
  · rfl
  · exact (delay t acc xs ht ha hx (by omega)).2.1

def peeled (t seed x f : Nat) (xs : List Nat) :=
  if seed+x < t then guarded t (seed+x) f xs else none

theorem peeled_eq (s e t seed x f : Nat) (xs : List Nat)
    (hs : s<P) (he : e<P) (pop : Complete e s xs.length)
    (ht : width t) (hx : ∀ v ∈ xs, v<t)
    (verified : permits cap (distance s e) f) :
    peeled t seed x f xs = source t seed (x::xs) := by
  rw [peeled,source]
  split
  · exact guarded_eq _ _ _ _ _ _ hs he pop ht (by assumption) hx verified
  · rfl

#print axioms length_iff
#print axioms delay
#print axioms peeled_eq
end Checked.Reduction
