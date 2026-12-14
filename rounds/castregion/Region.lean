/- Source and target regions are partial pure computations. All missed
   predicates lead to the same continuation. Live successful arguments
   carry their exact mathematical values. -/
namespace Region
open Chain

def guard (r : Interval) (x : Int) (body : Option α) : Option α :=
  if holds r x then body else none

/- One local move. The skipped corridor can do any deterministic pure
   work, including a checked conversion or a read with a residual cursor.
   The proof does not assume it succeeds. Its errors cannot be observed
   separately by the caller. -/
theorem fuse (x : Int) (wide small : Interval) (ok : inside small wide)
    (mid : Option α) (body : Int → α → Option β) :
    guard wide x (mid.bind fun y => guard small x (body x y)) =
      guard small x (mid.bind fun y => body x y) := by
  unfold guard
  by_cases h : holds small x
  · simp [h, widen _ _ x h ok]
  · cases mid <;> simp [h]

theorem context (x : Int) (wide small : Interval) (ok : inside small wide)
    (pre : Option α) (mid : α → Option β) (body : α → Int → β → Option γ)
    (fail : δ) (useResult : γ → δ) :
    (pre.bind fun p => guard wide x ((mid p).bind fun y =>
      guard small x (body p x y))).elim fail useResult =
    (pre.bind fun p => guard small x ((mid p).bind fun y =>
      body p x y)).elim fail useResult := by
  cases pre with
  | none => rfl
  | some p =>
    exact congrArg (fun r : Option γ => r.elim fail useResult)
      (fuse x wide small ok (mid p) (body p))

def pair (wide₁ wide₂ small₁ small₂ : Interval)
    (read : α → Option (Int × α)) (state : α) := do
  let (x,tail) ← read state
  guard wide₁ x (do
    let (y,rest) ← read tail
    guard wide₂ y (guard small₁ x (guard small₂ y (some (x,y,rest)))))

def compressed (small₁ small₂ : Interval)
    (read : α → Option (Int × α)) (state : α) := do
  let (x,tail) ← read state
  guard small₁ x (do
    let (y,rest) ← read tail
    guard small₂ y (some (x,y,rest)))

/- The reader is abstract. The equalities include the *actual residual
   state*, and hold even if either read fails, in either direction. -/
theorem records (wide₁ wide₂ small₁ small₂ : Interval)
    (hx : inside small₁ wide₁) (hy : inside small₂ wide₂)
    (read : α → Option (Int × α)) (state : α) :
    pair wide₁ wide₂ small₁ small₂ read state =
      compressed small₁ small₂ read state := by
  unfold pair compressed
  cases h : read state with
  | none => rfl
  | some p =>
    obtain ⟨x,tail⟩ := p
    simp only [guard]
    cases t : read tail with
    | none => simp [t]
    | some q =>
      obtain ⟨y,rest⟩ := q
      by_cases a : holds small₁ x
      · by_cases b : holds small₂ y
        · simp [t,a,b,widen _ _ x a hx,widen _ _ y b hy]
        · simp [t,a,b]
      · simp [a]

/- All intermediate widths can be dropped at once when the final guard
   is known to fit every predecessor. -/
theorem allWidths (x : Int) (small : Interval) (prior : List Interval)
    (nested : chain small prior) (mid : Option α) (body : Int → α → Option β) :
    prior.foldr (fun w k => guard w x k) (mid.bind fun y => guard small x (body x y)) =
      guard small x (mid.bind fun y => body x y) := by
  have insideAll := contained small prior nested
  clear nested
  induction prior with
  | nil =>
    cases mid <;> simp [guard]
  | cons w ws ih =>
    simp only [List.forall_mem_cons] at insideAll
    rw [List.foldr_cons, ih insideAll.right]
    by_cases h : holds small x
    · simp [guard,h,widen _ _ x h insideAll.left]
    · simp [guard,h]

/- Different failure labels and observable mutation invalidate the rule. -/
theorem errorOrder :
    let x := 256
    let y := 2^64
    let original := if x < 2^64 then if y < 2^64 then 1 else 2 else 1
    let moved := if x < 2^8 then if y < 2^64 then 0 else 2 else 1
    original ≠ moved := by decide

theorem cursorVisible :
    let x := 256
    let original := if x < 2^64 then [8] else [5,8]
    let moved := if x < 2^8 then [8] else [5,8]
    original ≠ moved := by decide

#print axioms fuse
#print axioms context
#print axioms records
#print axioms allWidths
#print axioms errorOrder
#print axioms cursorVisible
end Region
