namespace Checked.Reduction
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

def estimate (acc count elem : Nat) := acc + count*(elem-1)
def compute (acc count elem : Nat) := (acc + (count*(elem-1))%P)%P

theorem estimate_exact (acc count elem : Nat) (ha : acc<W)
    (hn : count<cap) (he : elem≤W) :
    estimate acc count elem < 2^192 ∧ estimate acc count elem < P ∧
    compute acc count elem = estimate acc count elem := by
  have hm : count*(elem-1) ≤ (cap-1)*W :=
    Nat.mul_le_mul (by omega) (by omega)
  have last : (cap-1)*W+W=2^192 := by decide
  have lim : 2^192<P := by decide
  have hn₀ : acc+count*(elem-1)<2^192 := by omega
  have hn₁ : acc+count*(elem-1)<P := by omega
  exact ⟨hn₀,hn₁,by unfold compute estimate; rw [Nat.add_mod_mod,Nat.mod_eq_of_lt hn₁]⟩

theorem maximum (elem : Nat) (xs : List Nat) (h : ∀ v ∈ xs, v<elem) :
    xs.sum ≤ xs.length*(elem-1) := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.forall_mem_cons] at h
    have := ih h.2
    rw [List.sum_cons,List.length_cons,Nat.add_mul,Nat.one_mul]
    omega

def Fits (t acc : Nat) (xs : List Nat) : Prop :=
  ∀ left right, xs=left++right →
    acc+left.sum<t ∧ field acc left = acc+left.sum ∧
      source t acc left = some (acc+left.sum)

theorem headroom (t elem acc : Nat) (xs : List Nat)
    (ht : t≤W) (ha : acc<t) (hx : ∀ v ∈ xs, v<elem)
    (room : estimate acc xs.length elem < t) :
    Fits t acc xs := by
  intro left right split
  have h₀ := maximum _ _ hx
  unfold estimate at room
  rw [split,List.sum_append] at h₀
  rw [split] at room
  have h₁ : acc+left.sum<t := by omega
  have big : W<P := by decide
  exact ⟨h₁,field_spec _ _ (by omega),by rw [source_spec _ _ _ ha,ite_eq_left h₁]⟩

-- First check the raw length. Only if it fits is the field estimate
-- trusted. Fallback can use the original checked recursion.
def Gates (t elem acc n f g : Nat) : Prop :=
  permits cap n f ∧ (f ≠ 0 → permits t (compute acc n elem) g)

def fast (f g : Nat) := f ≠ 0 ∧ g ≠ 0

theorem gates_exact (t elem acc n f g : Nat) (ht : width t)
    (he : elem<t) (ha : acc<t) (hn : n<P) (ok : Gates t elem acc n f g) :
    fast f g ↔ n<cap ∧ estimate acc n elem < t := by
  have hc : width cap := by left; exact ⟨by decide,Nat.le_refl _⟩
  have first := (admissible _ _ _ hc hn).mp ok.1
  have hw := width_le _ ht
  by_cases h : f = 0
  · unfold fast
    omega
  · obtain ⟨_,hp,eq⟩ := estimate_exact acc n elem (by omega) (by omega) (by omega)
    have checked := ok.2 h
    rw [eq,admissible _ _ _ ht hp] at checked
    unfold fast
    omega

theorem gate_witness (t elem acc n : Nat) (ht : width t) (hn : n<P) :
    ∃ f g, Gates t elem acc n f g := by
  have hc : width cap := by left; exact ⟨by decide,Nat.le_refl _⟩
  refine ⟨if n<cap then 1 else 0, if compute acc n elem < t then 1 else 0,?_,?_⟩
  · rw [admissible _ _ _ hc hn]
    split <;> omega
  · intro _
    have hp : compute acc n elem < P := Nat.mod_lt _ (by decide)
    rw [admissible _ _ _ ht hp]
    split <;> omega

def promoted (t acc f g : Nat) (xs : List Nat) :=
  if f = 0 then source t acc xs
  else if g = 0 then source t acc xs
  else some (field acc xs)

theorem promote (s e t elem acc f g : Nat) (xs : List Nat)
    (hs : s<P) (he : e<P) (pop : Complete e s xs.length)
    (ht : width t) (widen : elem<t) (ha : acc<t)
    (hx : ∀ v ∈ xs, v<elem) (ok : Gates t elem acc (distance s e) f g) :
    (fast f g → Fits t acc xs) ∧
    (promoted t acc f g xs = source t acc xs) := by
  have bound : distance s e < P := Nat.mod_lt _ (by decide)
  have gate := gates_exact _ _ _ _ _ _ ht widen ha bound ok
  have len := (length_iff _ _ _ hs he).mp pop
  rw [← len] at gate
  have all (h : fast f g) : Fits t acc xs :=
    headroom _ _ _ _ (width_le _ ht) ha hx (gate.mp h).2
  refine ⟨all,?_⟩
  unfold promoted
  split
  · rfl
  split
  · rfl
  obtain ⟨_,value,checked⟩ := all ⟨by assumption,by assumption⟩ xs [] (by simp)
  rw [value,checked]

-- Keep a first checked addition in the original position. The guarded
-- theorem only applies to its success branch.
def firstChecked (t seed x f g : Nat) (xs : List Nat) :=
  if seed+x<t then promoted t (seed+x) f g xs else none

theorem first_checked (s e t elem seed x f g : Nat) (xs : List Nat)
    (hs : s<P) (he : e<P) (pop : Complete e s xs.length)
    (ht : width t) (widen : elem<t)
    (hx : ∀ v ∈ xs, v<elem)
    (ok : seed+x<t → Gates t elem (seed+x) (distance s e) f g) :
    firstChecked t seed x f g xs = source t seed (x::xs) := by
  rw [firstChecked,source]
  split
  · exact (promote _ _ _ _ _ _ _ _ hs he pop ht widen (by assumption) hx (ok (by assumption))).2
  · rfl

#print axioms gates_exact
#print axioms gate_witness
#print axioms promote
#print axioms first_checked
end Checked.Reduction
