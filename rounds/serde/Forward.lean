-- Forwarding through a two-way tag match. A malformed record can advance
-- the cursor differently from a complete one. Thread the actual cursor on
-- each edge, not the entry binding or the binding of the other edge.
namespace Forward

inductive Decoder (State Left Right : Type) where
  | left (s : State) (x : Left)
  | right (s : State) (y : Right)
  | test (b : Bool) (yes no : Decoder State Left Right)

variable {S L R A : Type}

def returned : Decoder S L R → S × Sum L R
  | .left s x => (s, .inl x)
  | .right s y => (s, .inr y)
  | .test b yes no => if b then returned yes else returned no

def matchTag (f : S → L → A) (g : S → R → A) : S × Sum L R → A
  | (s, .inl x) => f s x
  | (s, .inr y) => g s y

def direct (f : S → L → A) (g : S → R → A) : Decoder S L R → A
  | .left s x => f s x
  | .right s y => g s y
  | .test b yes no => if b then direct f g yes else direct f g no

theorem exits (f : S → L → A) (g : S → R → A) (d : Decoder S L R) :
    matchTag f g (returned d) = direct f g d := by
  induction d with
  | left | right => rfl
  | test b a c ha hc => cases b <;> simp [returned, direct, ha, hc]

-- The decoder, continuation effects, and recursion state are arbitrary.
-- Fuel counts transitions only. This statement is independent of gas.
variable (decode : S → Decoder S L R) (next : S → L → S) (stop : S → R → A)

def original : Nat → S → Option A
  | 0, _ => none
  | n+1, s => matchTag (fun t x => original n (next t x))
      (fun t y => some (stop t y)) (returned (decode s))

def optimized : Nat → S → Option A
  | 0, _ => none
  | n+1, s => direct (fun t x => optimized n (next t x))
      (fun t y => some (stop t y)) (decode s)

theorem sequence (fuel : Nat) (s : S) :
    original decode next stop fuel s = optimized decode next stop fuel s := by
  induction fuel generalizing s with
  | zero => rfl
  | succ n ih => simp only [original, optimized, exits, ih]

#print axioms sequence
end Forward

-- Actual one-step symbolic observations. A linear term is a list of
-- (symbol, coefficient), with 0 denoting the constant one.
namespace Record
abbrev Term := List (Nat × Nat)
def sym (id : Nat) (delta : Nat := 0) : Term :=
  if delta == 0 then [(id,1)] else [(0,delta),(id,1)]

structure Exit where
  tail : Bool
  branch : List (Term × Bool)
  rc : List Term
  reads : List Nat
  writes : List Term
  args : List Term
  deriving DecidableEq

-- 1:rc 2:start 3:stop 4:out 5:end 6:count. Metering is projected
-- away except that its one range-check cell advances the pointer.
def aligned (e : Exit) : Bool :=
  let n := e.reads.length
  let rc := sym 1 (e.rc.length+1)
  let cursor := sym 2 n
  e.reads == List.range n &&
  if e.tail then
    n > 0 && e.writes.length == 3 &&
    e.args == [rc, cursor, sym 3, sym 4, sym 5 3, sym 6 (2^251 + 17*2^192)]
  else
    e.writes == [] &&
    (e.args == [rc, [], cursor, sym 3, [(0,1)], [], []] ||
     (n == 0 && e.args == [rc, [], cursor, sym 3, [], sym 4, sym 5]))

-- This is a relational boundary. For any branch and witness interpreter
-- over these normalized terms the admitted observations coincide.
def admits (eval : Term → Nat) (e : Exit) : Prop :=
  (∀ cell ∈ e.rc, eval cell < 2^128) ∧
  (∀ b ∈ e.branch, (eval b.1 != 0) = b.2)

theorem equivalent (a b : List Exit) (same : a = b)
    (layout : b.all aligned = true) (eval : Term → Nat) (e : Exit) :
    (e ∈ a ∧ admits eval e) ↔ (e ∈ b ∧ admits eval e ∧ aligned e = true) := by
  rw [same]
  exact ⟨fun h => ⟨h.1, h.2, List.all_eq_true.mp layout e h.1⟩, fun h => ⟨h.1,h.2.1⟩⟩

#print axioms equivalent
end Record
