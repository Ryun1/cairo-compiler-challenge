namespace Tail

-- Lowering semantics. Γ is the type of IR values including composites
-- and C is an arbitrary effect/result type for all remaining computation.
variable {V Γ C : Type}
abbrev Env (V Γ : Type) := V → Γ

def merge (e : Env V Γ) (m : V → Option V) (v : V) :=
  match m v with
  | some w => e w
  | none => e v

inductive Operand (V : Type) where
  | direct (v : V)
  | packed (lo hi : V)

def read (pack : Γ → Γ → Γ) (e : Env V Γ) : Operand V → Γ
  | .direct v => e v
  | .packed l h => pack (e l) (e h)

def clone (m : V → Option V) : Operand V → Operand V
  | .direct v => .direct ((m v).getD v)
  | .packed l h => .packed ((m l).getD l) ((m h).getD h)

-- Direct arguments, either packed field and arbitrary live-ins, even
-- when two assignments on the same incoming edge form a permutation.
theorem tail (pack : Γ → Γ → Γ) (e : Env V Γ) (m : V → Option V)
    (args : List (Operand V)) (call : List Γ → C) :
    call (args.map (read pack (merge e m))) =
    call ((args.map (clone m)).map (read pack e)) := by
  rw [List.map_map]
  congr 1
  apply List.map_congr_left
  intro arg _
  cases arg with
  | direct v => cases h : m v <;> simp [merge, h, read, clone]
  | packed l r => cases h : m l <;> cases k : m r <;> simp [merge, h, k, read, clone]

-- Unbounded iterations by induction over every finite prefix. The body τ
-- can stop with a result or error or pick an incoming edge and environment.
-- State can also carry a complete trace of prior effects.
variable {S : Type}
abbrev Edge (V Γ : Type) := Env V Γ × (V → Option V)

def run (τ : S → C ⊕ Edge V Γ) (resume : Edge V Γ → S) : Nat → S → Option C
  | 0, _ => none
  | n+1, s => match τ s with
    | .inl done => some done
    | .inr edge => run τ resume n (resume edge)

theorem prefixes (τ : S → C ⊕ Edge V Γ) (args : List (Operand V))
    (pack : Γ → Γ → Γ) (next : List Γ → S) (n : Nat) (s : S) :
    run τ (fun (e,m) => next (args.map (read pack (merge e m)))) n s =
    run τ (fun (e,m) => next ((args.map (clone m)).map (read pack e))) n s := by
  induction n generalizing s with
  | zero => rfl
  | succ n ih =>
    simp only [run]
    cases τ s with
    | inl => rfl
    | inr edge =>
      rcases edge with ⟨e,m⟩
      simp only [tail pack e m args next, ih]

-- Symbolic CASM from just after the final limb checks through the
-- outgoing recursive call. Each cell is an independent input plus a
-- literal, interpreted by addition modulo the field at instantiation.
inductive Input where
  | rc | gas | beginPtr | endPtr | debitLo | debitHi | creditLo | creditHi
  deriving DecidableEq
open Input
abbrev Cell := Input × Nat
abbrev Stack := List (Option Cell)

inductive Op where
  | ap (back add : Nat)
  | fp (back add : Nat)
  | pad (n : Nat)
  | tailcall (pc : Nat)
  deriving DecidableEq

def enter (carry : Bool) : Stack :=
  (if carry then [none, some (creditLo,0), none] else [some (creditLo,0)])
    ++ [none, some (debitHi,0), some (debitLo,0), some (gas,0), some (rc,0)]

def frame : Nat → Option Cell
  | 3 => some (creditHi,0)
  | 7 => some (endPtr,0)
  | 8 => some (beginPtr,0)
  | _ => none

def execute (s : Stack) : List Op → Option Stack
  | [.tailcall 283] => some ((s.take 8).reverse)
  | .ap (b+1) k :: rest => do
    let (v,n) ← (s[b]?).join
    execute (some (v,n+k) :: s) rest
  | .fp b k :: rest => do
    let (v,n) ← frame b
    execute (some (v,n+k) :: s) rest
  | .pad n :: rest => execute (List.replicate n none ++ s) rest
  | _ => none

def expected (carry : Bool) (refund : Nat) : Stack :=
  [(rc,1), (gas,refund), (beginPtr,1), (endPtr,0), (debitLo,0), (debitHi,0),
   (creditLo,0), (creditHi, if carry then 1 else 0)].map some

-- BEGIN DECODED
def oldPlain : List Op :=
  [.pad 2, .ap 8 1, .ap 8 180, .ap 5 0, .fp 3 0, .ap 4 0, .ap 4 0, .fp 8 1, .fp 7 0, .ap 14 0, .ap 14 0, .ap 8 0, .ap 8 0, .tailcall 283]
def oldCarry : List Op :=
  [.ap 8 1, .ap 8 0, .ap 4 0, .fp 3 1, .ap 4 0, .ap 4 0, .fp 8 1, .fp 7 0, .ap 14 0, .ap 14 0, .ap 8 0, .ap 8 0, .tailcall 283]
def newPlain : List Op :=
  [.ap 6 1, .ap 6 400, .fp 8 1, .fp 7 0, .ap 8 0, .ap 8 0, .ap 7 0, .fp 3 0, .tailcall 283]
def newCarry : List Op :=
  [.ap 8 1, .ap 8 0, .fp 8 1, .fp 7 0, .ap 10 0, .ap 10 0, .ap 8 0, .fp 3 1, .tailcall 283]
-- END DECODED

theorem records :
    execute (enter false) oldPlain = some (expected false 180) ∧
    execute (enter false) newPlain = some (expected false 400) ∧
    execute (enter true) oldCarry = some (expected true 0) ∧
    execute (enter true) newCarry = some (expected true 0) := by
  decide +kernel

-- Initial gas must be sufficient for the old path. The new threshold
-- is deliberately lower, so equal gas observations are not claimed.
theorem budget (g : Nat) (enough : 3910 ≤ g) :
    3510 ≤ g ∧ g-3910 + 180 + 620 = g-3510 + 400 ∧
    g-3910 + 400 = g-3510 := by omega

-- Swapping the two debit offsets in the new no-carry copy is observable.
example :
    execute (enter false) ((newPlain.set 4 (.ap 7 0)).set 5 (.ap 9 0)) ≠ some (expected false 400) := by
  decide +kernel

#print axioms tail
#print axioms prefixes
#print axioms records
#print axioms budget
end Tail
