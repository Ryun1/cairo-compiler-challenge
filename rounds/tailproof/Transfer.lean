import Std

namespace Checked.Tail

-- A move transfers the whole value, including every cell of a
-- multi-word value. Type IDs are interned consistently across the pair.
structure Move where
  src : Nat
  dst : Nat
  ty : Nat
  width : Nat
  deriving DecidableEq

def names (ms : List Move) := ms.flatMap fun a => [a.src,a.dst]

abbrev Env (α : Type) := Nat → Option α

-- A source call reads its arguments from one snapshot. A chain of
-- linear renames reads the current environment after each move.
def assign (m : Env α) (a : Move) (v : Option α) : Env α := fun k =>
  if k = a.dst then v else if k = a.src then none else m k

def parallel (snapshot : Env α) : List Move → Env α → Env α
  | [], m => m
  | a::ms, m => parallel snapshot ms (assign m a (snapshot a.src))

def serial : List Move → Env α → Env α
  | [], m => m
  | a::ms, m => serial ms (assign m a (m a.src))

theorem transfer (ms : List Move) (disjoint : (names ms).Nodup) (snapshot m : Env α)
    (same : ∀ k ∈ names ms, m k = snapshot k) :
    serial ms m = parallel snapshot ms m := by
  induction ms generalizing m with
  | nil => rfl
  | cons a ms ih =>
    change (a.src :: a.dst :: names ms).Nodup at disjoint
    change ∀ k ∈ a.src :: a.dst :: names ms, _ at same
    obtain ⟨h₀,h⟩ := List.nodup_cons.mp disjoint
    obtain ⟨h₁,hd⟩ := List.nodup_cons.mp h
    rw [serial,parallel,same a.src (by simp)]
    apply ih hd
    intro k hk
    have ne₀ : k ≠ a.src := by rintro rfl; exact h₀ (by simp [hk])
    have ne₁ : k ≠ a.dst := by rintro rfl; exact h₁ hk
    simp only [assign,ne₁,ne₀,↓reduceIte]
    exact same _ (by simp [hk])

theorem untouched (ms : List Move) (m : Env α) (k : Nat) (h : k ∉ names ms) :
    serial ms m k = m k := by
  induction ms generalizing m with
  | nil => rfl
  | cons a ms ih =>
    change k ∉ a.src :: a.dst :: names ms at h
    simp only [List.mem_cons,not_or] at h
    rw [serial,ih _ h.2.2]
    simp [assign,h.1,h.2.1]

theorem resources (ms : List Move) (d : (names ms).Nodup) (m : Env α)
    (a : Move) (ha : a ∈ ms) :
    serial ms m a.dst = m a.src ∧ serial ms m a.src = none := by
  induction ms generalizing m with
  | nil => simp at ha
  | cons b ms ih =>
    change (b.src :: b.dst :: names ms).Nodup at d
    obtain ⟨h₀,h⟩ := List.nodup_cons.mp d
    obtain ⟨h₁,hd⟩ := List.nodup_cons.mp h
    simp only [List.mem_cons,not_or] at h₀
    rw [serial]
    rcases List.mem_cons.mp ha with rfl|tail
    · rw [untouched _ _ _ h₁,untouched _ _ _ h₀.2]
      simp [assign,h₀.1]
    · have mem : a.src ∈ names ms := List.mem_flatMap.mpr ⟨a,tail,by simp⟩
      have neq₁ : a.src ≠ b.dst := fun eq => h₁ (eq ▸ mem)
      have neq₀ : a.src ≠ b.src := fun eq => h₀.2 (eq ▸ mem)
      simpa [assign,neq₁,neq₀] using ih hd (assign m b (m b.src)) tail

-- A body step has an arbitrary observable event and either a final
-- outcome (including a panic) or a live argument environment. Using a
-- relation permits several legal witnesses. Gas-sensitive decisions
-- must agree before instantiating this shared body relation.
inductive Step (α β : Type) where
  | recur (args : Env α)
  | done (result : β)

abbrev Body (α β ε : Type) := Env α → ε → Step α β → Prop

inductive Calls (ms : List Move) (body : Body α β ε) : Env α → List ε → β → Prop
  | done : body env ev (.done result) → Calls ms body env [ev] result
  | call : body env ev (.recur args) →
    Calls ms body (parallel args ms args) rest result →
    Calls ms body env (ev::rest) result

inductive Jumps (ms : List Move) (body : Body α β ε) : Env α → List ε → β → Prop
  | done : body env ev (.done result) → Jumps ms body env [ev] result
  | jump : body env ev (.recur args) →
    Jumps ms body (serial ms args) rest result →
    Jumps ms body env (ev::rest) result

theorem simulation (ms : List Move) (d : (names ms).Nodup) (body : Body α β ε)
    (env : Env α) (events : List ε) (result : β) :
    Calls ms body env events result ↔ Jumps ms body env events result := by
  have eq : ∀ m : Env α, serial ms m = parallel m ms m :=
    fun m => transfer ms d m m (by simp)
  constructor
  · intro run
    induction run with
    | done h => exact .done h
    | call h _ ih => exact .jump h (by rw [eq]; exact ih)
  · intro run
    induction run with
    | done h => exact .done h
    | jump h _ ih => exact .call h (by rw [← eq]; exact ih)

#print axioms simulation
#print axioms resources
end Checked.Tail
