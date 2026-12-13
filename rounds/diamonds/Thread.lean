-- Typed semantics of a stateful variant join with a shared continuation.
-- The state parameter S contains the carried SSA values, which the arms
-- cannot read. W includes every effect an arm can observe and its trace.
namespace Thread
variable {Tag : Type} {Val : Tag → Type} {S W R E Out : Type}

inductive Outcome (W R E : Type) where
  | ok : W → R → Outcome W R E
  | fail : W → E → Outcome W R E

def finish (cont : W → R → S → Outcome W Out E) (s : S) :
    Outcome W R E → Outcome W Out E
  | .ok w r => cont w r s
  | .fail w e => .fail w e

def dispatch (arm : (i : Tag) → Val i → W → Outcome W R E)
    (cont : W → R → S → Outcome W Out E) (w : W)
    (join : (Sigma Val) × S) : Outcome W Out E :=
  finish cont join.2 (arm join.1.1 join.1.2 w)

-- A predecessor's new exit chooses the same arm, binds its typed input
-- and carries state to the common successor. The equalities are the
-- local certificate. They do not assume any algebraic property of an arm.
theorem thread (arm : (i : Tag) → Val i → W → Outcome W R E)
    (cont : W → R → S → Outcome W Out E) (w : W)
    (old : Sigma Val) (s : S) (i : Tag) (v : Val i) (s' : S)
    (sameVariantAndPayload : old = ⟨i, v⟩) (sameState : s = s') :
    dispatch arm cont w (old, s) = finish cont s' (arm i v w) := by
  subst old s'
  rfl

-- Produce arbitrary predecessor effects including early failure and let
-- the selected arm run once. Both failure and success retain the world.
theorem closedJoin {Pred : Type}
    (before : Outcome W Pred E) (tag : Pred → Tag)
    (input : (p : Pred) → Val (tag p)) (state : Pred → S)
    (arm : (i : Tag) → Val i → W → Outcome W R E)
    (cont : W → R → S → Outcome W Out E)
    (direct : Pred → W → Outcome W R E) (carried : Pred → S)
    (forward : ∀ p w, direct p w = arm (tag p) (input p) w)
    (unchanged : ∀ p, carried p = state p) :
    (match before with
      | .fail w e => Outcome.fail w e
      | .ok w p => dispatch arm cont w (⟨tag p, input p⟩, state p)) =
    (match before with
      | .fail w e => Outcome.fail w e
      | .ok w p => finish cont (carried p) (direct p w)) := by
  cases before with
  | fail => rfl
  | ok w p => simp [dispatch, forward, unchanged]

-- No incorrect pairing of payload and state is sound for every consumer.
theorem separation {A B : Type} (x y : A × B)
    (all : ∀ obs : A → B → A × B, obs x.1 x.2 = obs y.1 y.2) : x = y :=
  all Prod.mk
end Thread
