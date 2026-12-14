/- Model the observable dictionary by key presence and last value. The
   initial value of every previously unseen key is zero. Visible entries
   include all touched keys, even those finally holding the zero value. -/
namespace Dictionary

variable {K V : Type} [DecidableEq K]
abbrev State (K V : Type) := K → Option V

structure Row (K V : Type) where
  key : K
  old : V
  new : V

def set (s : State K V) (k : K) (v : V) : State K V :=
  fun q => if q = k then some v else s q

def load (z : V) (s : State K V) (k : K) : V := (s k).getD z

theorem overwrite (s : State K V) (k : K) (v w : V) :
    set (set s k v) k w = set s k w := by
  funext q
  by_cases h : q = k <;> simp [set, h]

theorem own (z : V) (s : State K V) (k : K) (v : V) :
    load z (set s k v) k = v := by simp [load, set]

theorem other (z : V) (s : State K V) (k q : K) (v : V) (h : q ≠ k) :
    load z (set s k v) q = load z s q := by simp [load, set, h]

theorem presence (s : State K V) (k : K) (z : V) :
    set s k z k = some z := by simp [set]

section Traces
variable [DecidableEq V]

def run (z : V) (s : State K V) : List (Row K V) → Option (State K V)
  | [] => some s
  | r :: rs =>
    if load z s r.key = r.old then run z (set s r.key r.new) rs else none

theorem splitTrace (z : V) (s : State K V) (xs ys : List (Row K V)) :
    run z s (xs ++ ys) = (run z s xs).bind (fun t => run z t ys) := by
  induction xs generalizing s with
  | nil => simp [run]
  | cons x xs ih =>
    simp only [List.cons_append, run]
    split <;> simp [ih]

/- No assumption that the first old value is a valid witness. Invalid
   traces fail on both sides. In particular, a forged second old value
   would invalidate the two-step trace, and cannot be used as a free input. -/
theorem pair (z : V) (s : State K V) (k : K) (a v w : V) (suffix : List (Row K V)) :
    run z s (⟨k,a,v⟩ :: ⟨k,v,w⟩ :: suffix) =
    run z s (⟨k,a,w⟩ :: suffix) := by
  simp [run, own, overwrite]

theorem forged (z : V) (s : State K V) (k : K) (a v b w : V)
    (bad : v ≠ b) (suffix : List (Row K V)) :
    run z s (⟨k,a,v⟩ :: ⟨k,b,w⟩ :: suffix) = none := by
  simp [run, own, bad]

theorem context (z : V) (s : State K V) (k : K) (a v w : V)
    (pre post : List (Row K V)) :
    run z s (pre ++ ⟨k,a,v⟩ :: ⟨k,v,w⟩ :: post) =
    run z s (pre ++ ⟨k,a,w⟩ :: post) := by
  rw [splitTrace, splitTrace]
  cases run z s pre <;> simp [pair]

omit [DecidableEq K] [DecidableEq V] in
theorem touched (pre post : List (Row K V)) (k q : K) (a v w : V) :
    q ∈ (pre ++ ⟨k,a,v⟩ :: ⟨k,v,w⟩ :: post).map Row.key ↔
    q ∈ (pre ++ ⟨k,a,w⟩ :: post).map Row.key := by
  simp

/- The same ordered list of possible keys can be used for both images.
   This covers any ascending order supplied by dictionary squash. -/
def entries (z : V) (s : State K V) (order : List K) :=
  order.filterMap fun k => (s k).map fun v => (k,z,v)

theorem squashed (z : V) (k : K) (a v w : V) (pre post : List (Row K V))
    (order : List K) :
    (run z (fun _ => none) (pre ++ ⟨k,a,v⟩ :: ⟨k,v,w⟩ :: post)).map
      (fun t => entries z t order) =
    (run z (fun _ => none) (pre ++ ⟨k,a,w⟩ :: post)).map
      (fun t => entries z t order) := by rw [context]

end Traces

theorem reopened (z : V) (s : State K V) (k : K) (v : V) (write : V → V)
    (observe : V → State K V → β) :
    let t := set s k v
    observe (load z t k) (set t k (write (load z t k))) =
    observe v (set s k (write v)) := by simp [own, overwrite]

/- A checked arithmetic branch either commits the second write or
   finalizes the original entry first. In the latter case arbitrary later
   work, including panic destruction, observes the original state. -/
def source (z : V) (s : State K V) (k : K) (v : V)
    (guard : V → Option V) (ok : V → State K V → β) (err : State K V → β) : β :=
  let t := set s k v
  match guard v with
  | none => err t
  | some w => ok (load z t k) (set t k w)

def target (s : State K V) (k : K) (v : V)
    (guard : V → Option V) (ok : V → State K V → β) (err : State K V → β) : β :=
  match guard v with
  | none => err (set s k v)
  | some w => ok v (set s k w)

theorem branch (z : V) (s : State K V) (k : K) (v : V)
    (guard : V → Option V) (ok : V → State K V → β) (err : State K V → β) :
    source z s k v guard ok err = target s k v guard ok err := by
  cases h : guard v <;> simp [source, target, h, own, overwrite]

theorem requiredFallback :
    let s : State Nat Nat := fun _ => none
    entries 0 (set s 4 0) [4] ≠ entries 0 s [4] := by decide

theorem distinctKeys :
    let s : State Nat Nat := fun _ => none
    load 0 (set s 4 11) 5 ≠ 11 := by decide

/- Gas constants of the pinned implementation, before branch balancing.
   The extra repeated row precharges two access steps and the unique
   squash price. Squash refunds the difference with a repeated key. -/
def unique : Nat := 46*100 + 6*70
def repeated : Nat := 9*100 + 70
def prepaid (n : Nat) := n * (2*100 + unique)
def refund (n k : Nat) := (n - k) * (unique - repeated)
def net (n k : Nat) := prepaid n - refund n k

theorem precharge (n : Nat) : prepaid (n+1) = prepaid n + 5220 := by
  unfold prepaid unique
  omega

theorem refundChange (n k : Nat) (h : k ≤ n) : refund (n+1) k = refund n k + 4050 := by
  unfold refund unique repeated
  omega

theorem resourceChange (n k : Nat) (h : k ≤ n) : net (n+1) k = net n k + 1170 := by
  unfold net prepaid refund unique repeated
  omega

theorem refundObservable (n k : Nat) (h : k ≤ n) : refund (n+1) k ≠ refund n k := by
  rw [refundChange n k h]
  omega

#print axioms overwrite
#print axioms own
#print axioms other
#print axioms presence
#print axioms splitTrace
#print axioms pair
#print axioms forged
#print axioms context
#print axioms touched
#print axioms squashed
#print axioms reopened
#print axioms branch
#print axioms requiredFallback
#print axioms distinctKeys
#print axioms precharge
#print axioms refundChange
#print axioms resourceChange
#print axioms refundObservable
end Dictionary
