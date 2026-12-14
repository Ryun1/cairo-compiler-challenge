-- After regions/advance/Advance.lean.
namespace Family
open Advance

-- Calls are keyed by generated function identity. Regions carry
-- a vector of starting argument facts. No origin from an earlier
-- iteration, sibling or different argument can justify this lookup.
inductive Origin where
  | unknown | zero | range
  deriving DecidableEq

structure Entry where
  target : Nat
  args : List Origin

def entries (id : Nat) (calls : List Entry) : List (List Origin) :=
  (calls.filter (fun e => e.target == id)).map Entry.args

def lookup (calls : List Entry) (id pos : Nat) : Option Origin :=
  match entries id calls with
  | [args] => args[pos]?
  | _ => none

theorem disjoint (calls : List Entry) (id pos : Nat) (other : Entry) (h : other.target ≠ id) :
    lookup (other::calls) id pos = lookup calls id pos := by
  simp [lookup, entries, h]

theorem unique (calls : List Entry) (id pos : Nat) (o : Origin)
    (h : lookup calls id pos = some o) :
    ∃ args, entries id calls = [args] ∧ args[pos]? = some o := by
  unfold lookup at h
  split at h
  · exact ⟨_, by assumption, h⟩
  · contradiction

-- Compose any number of loops with user-visible state, including
-- the trace so far. Halted executions never enter a later loop.
variable {S E : Type}

structure Region (S E : Type) where
  source : S → Except E S
  target : S → Except E S
  exactAt : ∀ s, source s = target s

def execute (mode : Region S E → S → Except E S) :
    List (Region S E) → S → Except E S
  | [], s => .ok s
  | loop::rest, s =>
    match mode loop s with
    | .error e => .error e
    | .ok t => execute mode rest t

theorem sequence (rs : List (Region S E)) (s : S) :
    execute Region.source rs s = execute Region.target rs s := by
  induction rs generalizing s with
  | nil => rfl
  | cons r rs ih =>
    rw [execute,execute,r.exactAt]
    cases r.target s with
    | error => rfl
    | ok t => exact ih t

-- Each loop initializes its own zero cursor. Its spans, trip count,
-- passed state and even stopping rule may depend on previous outputs.
def cursor {A B : Type} (body : Nat → Option A → Option B → S → Step S (Except E S))
    (last fuel : S → Nat) (xs : S → List A) (ys : S → List B)
    (finish : Outcome S (Except E S) → Except E S) : Region S E where
  source s := finish (indexed body (last s) (fuel s) (xs s) (ys s) 0 s)
  target s := finish (advanced body (last s) (fuel s) (xs s) (ys s) 0 s)
  exactAt s := congrArg finish (closed body (last s) (fuel s) (xs s) (ys s) s)

-- An origin assumption must not transfer to a second carried index.
example : ([4, 9] : List Nat)[1]? ≠ ([4, 9] : List Nat).head? := by decide

#print axioms unique
#print axioms disjoint
#print axioms sequence
#print axioms cursor
end Family
