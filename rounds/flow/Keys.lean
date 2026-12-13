import Std

namespace Keys
variable {Input Key State Result Event : Type}

-- Use an arbitrary ordered function, with no assumptions of symmetry or
-- collision resistance. Observe every storage effect, including failures.
abbrev Action (K S R E : Type) := K → S → List E × S × R

def issue (key : Input → Key) (x : Input)
    (read : Action Key State Result Event)
    (intervene : Result → State → List Event × State)
    (write : Action Key State Result Event) (s : State) :
    List Event × State × Result :=
  let (first, s, r) := read (key x) s
  let (middle, s) := intervene r s
  let (last, s, result) := write (key x) s
  (first ++ middle ++ last, s, result)

def reuse (saved : Key)
    (read : Action Key State Result Event)
    (intervene : Result → State → List Event × State)
    (write : Action Key State Result Event) (s : State) :
    List Event × State × Result :=
  let (first, s, r) := read saved s
  let (middle, s) := intervene r s
  let (last, s, result) := write saved s
  (first ++ middle ++ last, s, result)

theorem effects (key : Input → Key) (x : Input)
    (read : Action Key State Result Event)
    (intervene : Result → State → List Event × State)
    (write : Action Key State Result Event) (s : State) :
    issue key x read intervene write s = reuse (key x) read intervene write s := by
  rfl

-- Every path to a use must supply the correct key for the same input.
theorem available {Edge : Type} (key : Input → Key)
    (x : Edge → Input) (known : Edge → Option Key)
    (all : ∀ e, known e = some (key (x e)))
    (edge : Edge) (saved : Key) (hit : known edge = some saved)
    (act : Action Key State Result Event) (s : State) :
    act saved s = act (key (x edge)) s := by
  rw [all] at hit
  rw [Option.some.inj hit]

-- Caching the read instead of its key would be observably wrong.
example : (fun (_ : Nat) (s : Nat) => s) 7 8 ≠ (fun (_ : Nat) (s : Nat) => s) 7 9 := by decide
#print axioms effects
#print axioms available
end Keys
