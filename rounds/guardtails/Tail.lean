-- Known constructor and its sole use are adjacent. The continuation
-- may perform arbitrary effects. Its trace and result are a single T.
namespace GuardTail

variable {I : Type} {Payload : I → Type} {T : Type}

def consume (arms : (tag : I) → Payload tag → T)
    (value : Sigma Payload) := arms value.fst value.snd

theorem known (arms : (tag : I) → Payload tag → T)
    (tag : I) (v : Payload tag) :
    consume arms ⟨tag,v⟩ = arms tag v := rfl

def choose (no yes : Unit → T) (v : Bool) := if v then yes () else no ()

theorem inverted (no yes : Unit → T) (tag : Bool) (payload : Unit) :
    choose no yes (!tag) = (if tag then no else yes) payload := by
  cases tag <;> cases payload <;> rfl

-- Only the matched value is consumed. Everything before its construction
-- is retained, including an earlier exception.
theorem effects {E S R : Type} (before : Except E S) (tag : Bool)
    (a b : S → Unit → Except E R) :
    (before.bind fun s => choose (a s) (b s) (!tag)) =
    (before.bind fun s => (if tag then a s else b s) ()) := by
  cases before <;> cases tag <;> rfl

#print axioms known
#print axioms inverted
#print axioms effects
end GuardTail
