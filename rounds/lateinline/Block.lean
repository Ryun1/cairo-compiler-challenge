import Std

-- A total, single-result SSA instruction. The supplied semantics may
-- construct a tuple or a tagged result. It cannot inspect the caller's
-- registers outside its argument list, trap, consume gas or issue effects.
namespace Late
variable {α : Type}
abbrev State (α : Type) := Nat → α
structure Instr (α : Type) where
  dst : Nat
  args : List Nat
  eval : List α → α

def write (s : State α) (k : Nat) (v : α) : State α :=
  fun i => if i = k then v else s i

def step (s : State α) (inst : Instr α) : State α :=
  write s inst.dst (inst.eval (inst.args.map s))

def run (s : State α) (code : List (Instr α)) := code.foldl step s

def rename (ρ : Nat → Nat) (inst : Instr α) : Instr α :=
  {inst with dst := ρ inst.dst, args := inst.args.map ρ}

-- Distinct parameters may use the same caller variable. Definitions
-- must have fresh names, including the caller's original result name.
def valid (ρ : Nat → Nat) (code : List (Instr α)) :=
  ∀ i ∈ code, ∀ k, ρ k = ρ i.dst → k = i.dst

theorem simulate (code : List (Instr α)) (s : State α) (ρ : Nat → Nat)
    (fresh : valid ρ code) :
    run (s ∘ ρ) code = run s (code.map (rename ρ)) ∘ ρ := by
  induction code generalizing s with
  | nil => rfl
  | cons a rest ih =>
    have h : step (s ∘ ρ) a = step s (rename ρ a) ∘ ρ := by
      funext k
      have same : ρ k = ρ a.dst ↔ k = a.dst :=
        ⟨fresh a (by simp) k, fun e => congrArg ρ e⟩
      simp [step,write,rename,List.map_map,same]
    have tail : valid ρ rest := fun i hi => fresh i (by simp [hi])
    rw [List.map_cons]
    change run (step (s ∘ ρ) a) rest = run (step s (rename ρ a)) (rest.map (rename ρ)) ∘ ρ
    rw [h, ih _ tail]

theorem outside (code : List (Instr α)) (s : State α) (k : Nat)
    (unused : ∀ i ∈ code, k ≠ i.dst) : run s code k = s k := by
  induction code generalizing s with
  | nil => rfl
  | cons a rest ih =>
    change run (step s a) rest k = _
    rw [ih _ (fun i hi => unused i (by simp [hi]))]
    simp [step,write,unused a (by simp)]

-- Any continuation observing only the result and the live-in cells
-- sees the same data. A returned alias with no final definition is
-- excluded by the recognizer.
theorem splice (code : List (Instr α)) (s : State α) (ρ : Nat → Nat)
    (result : Nat) (live : List Nat)
    (fresh : valid ρ code) (privateCells : ∀ k ∈ live, ∀ i ∈ code, k ≠ ρ i.dst) :
    let inlined := run s (code.map (rename ρ))
    (inlined (ρ result), live.map inlined) = (run (s ∘ ρ) code result, live.map s) := by
  dsimp
  rw [simulate code s ρ fresh]
  apply Prod.ext
  · rfl
  · apply List.map_congr_left
    intro k hk
    apply outside
    intro i hi
    obtain ⟨inst,hinst,rfl⟩ := List.mem_map.mp hi
    exact privateCells k hk inst hinst

#print axioms Late.simulate
#print axioms Late.splice
end Late
