import Std

namespace Ownership

-- S contains the ordered ready stack and pending merge states, the
-- analyzer (including its next placeholder), and an optional event
-- trace. Each edge transition includes the eager merge and readiness
-- side effects. No commutativity, idempotence or purity of *updates*
-- is required. In contrast the projected observation is read-only.
variable {S I E B R : Type}
variable (copy : I → I) (send : E → I → S → S)

def allCopies (i : I) (s : S) : List E → S
  | [] => s
  | e::rest => allCopies i (send e (copy i) s) rest

def ownedLast (i : I) (s : S) : List E → S
  | [] => s
  | [e] => send e i s
  | e::f::rest => ownedLast i (send e (copy i) s) (f::rest)

theorem distribute (faithful : ∀ i, copy i = i)
    (i : I) (s : S) (edges : List E) :
    ownedLast copy send i s edges = allCopies copy send i s edges := by
  induction edges generalizing s with
  | nil => rfl
  | cons e es ih =>
    cases es with
    | nil => simp [ownedLast,allCopies,faithful]
    | cons f rest =>
      rw [ownedLast,allCopies]
      exact ih _

-- Taking one ready block, visiting it and transferring its statements
-- yields its exit map, outgoing arms in order and the next machine state.
variable (visit : S → Option (B × I × List E × S))
variable (read : B → I → R)

def original : Nat → S → List (B × R) × S
  | 0,s => ([],s)
  | fuel+1,s =>
    match visit s with
    | none => ([],s)
    | some (b,i,edges,t) =>
      let next := allCopies copy send i t edges
      let value := read b i
      let out := original fuel next
      ((b,value)::out.1,out.2)

def projected : Nat → S → List (B × R) × S
  | 0,s => ([],s)
  | fuel+1,s =>
    match visit s with
    | none => ([],s)
    | some (b,i,edges,t) =>
      let value := read b i
      let next := ownedLast copy send i t edges
      let out := projected fuel next
      ((b,value)::out.1,out.2)

-- Equality at each finite prefix also preserves which blocks are never
-- visited. Taking read := fun _ i => i checks the full exit states.
theorem allPrefixes (faithful : ∀ i, copy i = i) (fuel : Nat) (s : S) :
    projected copy send visit read fuel s = original copy send visit read fuel s := by
  induction fuel generalizing s with
  | zero => rfl
  | succ n ih =>
    rw [projected,original]
    cases visit s with
    | none => rfl
    | some value =>
      obtain ⟨b,i,es,t⟩ := value
      simp only [distribute copy send faithful, ih]

def clones : List E → Nat
  | [] => 0
  | [_] => 0
  | _::e::rest => 1 + clones (e::rest)

theorem cost (es : List E) : clones es + (if es.isEmpty then 0 else 1) = es.length := by
  induction es with
  | nil => rfl
  | cons e es ih =>
    cases es with
    | nil => rfl
    | cons f rest =>
      simp only [clones,List.isEmpty_cons,Bool.false_eq_true,ite_false,List.length_cons] at ih ⊢
      omega

-- A reversed visitation order can change the trace even if sending
-- each edge always starts from the right source map.
example : ownedLast id (fun e (_ : Nat) s => e::s) 0 [] [0,1] ≠
    allCopies id (fun e (_ : Nat) s => e::s) 0 [] [1,0] := by decide

#print axioms Ownership.distribute
#print axioms Ownership.allPrefixes
#print axioms Ownership.cost
end Ownership
