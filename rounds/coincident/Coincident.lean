-- A store is partial. An SSA name introduced in one arm is unavailable
-- in the other arm unless a later join names it in the substitution.
namespace Coincident
abbrev Name := Nat
abbrev Names := List (Name × Name)
abbrev Store (V : Type) := Name → Option V

def same (names : Names) (x y : Name) := x=y ∨ (x,y) ∈ names

def agree {V} (names : Names) (a b : Store V) :=
  ∀ x y u v, same names x y → a x = some u → b y = some v → u = v

def bind {V} (σ : Store V) (x : Name) (v : V) : Store V :=
  fun k => if k=x then some v else σ k

-- Fresh, distinct constructor outputs are local to different arms.
def fresh {V} (a b : Store V) (names : Names) (x y : Name) :=
  x≠y ∧ a y = none ∧ b x = none ∧
  ∀ p ∈ names, p.1 ≠ x ∧ p.2 ≠ y

theorem extend {V} {a b : Store V} {names : Names} {x y : Name} (v : V)
    (compatible : agree names a b) (ssa : fresh a b names x y) :
    agree ((x,y)::names) (bind a x v) (bind b y v) := by
  obtain ⟨ne,ay,bx,free⟩ := ssa
  intro i j l r related left right
  simp only [same,List.mem_cons, Prod.mk.injEq] at related
  simp only [bind] at left right
  rcases related with e | ⟨rfl,rfl⟩ | pair
  · subst j
    by_cases h : i=x
    · subst i
      simp [ne,bx] at right
    by_cases k : i=y
    · subst i
      simp [Ne.symm ne,ay] at left
    exact compatible _ _ _ _ (.inl rfl) (by simpa [h] using left) (by simpa [k] using right)
  · simp at left right
    exact left.symm.trans right
  · obtain ⟨h,k⟩ := free (i,j) pair
    exact compatible _ _ _ _ (.inr pair) (by simpa [h] using left) (by simpa [k] using right)

inductive Aligned {A B : Type} (rel : A → B → Prop) : List A → List B → Prop
  | nil : Aligned rel [] []
  | cons {x y xs ys} (head : rel x y) (tail : Aligned rel xs ys) :
      Aligned rel (x::xs) (y::ys)

def reads {V} (s : Store V) (xs : List Name) (vs : List V) :=
  Aligned (fun x v => s x = some v) xs vs

theorem inputs {V} {a b : Store V} {names : Names} {xs ys : List Name} {ls rs : List V}
    (compatible : agree names a b) (relation : Aligned (same names) xs ys)
    (left : reads a xs ls) (right : reads b ys rs) : ls = rs := by
  induction relation generalizing ls rs with
  | nil => cases left; cases right; rfl
  | cons eq _ ih =>
    cases left with
    | cons l ls =>
      cases right with
      | cons r rs =>
        rw [compatible _ _ _ _ eq l r, ih ls rs]

-- Shape includes the result type, variant or exact literal. The same
-- shape with the same ordered fields has one deterministic meaning.
inductive Trace {V Shape : Type} (construct : Shape → List V → V) :
    Names → Store V → Store V → Prop
  | start (s : Store V) : Trace construct [] s s
  | step {a b names x y xs ys l r} (shape : Shape)
      (prev : Trace construct names a b) (ssa : fresh a b names x y)
      (relation : Aligned (same names) xs ys)
      (left : reads a xs l) (right : reads b ys r) :
      Trace construct ((x,y)::names) (bind a x (construct shape l)) (bind b y (construct shape r))

theorem maintains {V Shape : Type} {construct : Shape → List V → V}
    {names a b} (steps : Trace construct names a b) : agree names a b := by
  induction steps with
  | start =>
    intro i j l r equal left right
    simp [same] at equal
    subst j
    exact Option.some.inj (left.symm.trans right)
  | step s _ ssa relation left right ih =>
    have e := inputs ih relation left right
    rw [e]
    exact extend _ ih ssa

-- The suffix is arbitrary. For a return, use the return observations.
-- For a goto, order the inputs by the common destination keys. The same
-- successor can itself fail, return, or have effects on the shared state.
theorem remove {V Shape Outcome : Type} {construct : Shape → List V → V}
    {names a b xs ys ls rs} (steps : Trace construct names a b)
    (relation : Aligned (same names) xs ys)
    (left : reads a xs ls) (right : reads b ys rs)
    (selectLeft : Bool) (suffix : List V → Outcome) :
    (if selectLeft then suffix ls else suffix rs) = suffix ls := by
  rw [inputs (maintains steps) relation left right]
  simp

#print axioms extend
#print axioms inputs
#print axioms maintains
#print axioms remove
end Coincident
