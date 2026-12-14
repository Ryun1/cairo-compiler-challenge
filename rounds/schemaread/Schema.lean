/- Pure scalar wire records. Each field consumes exactly one cell.
   This statement concerns a private cursor. An externally observable
   residual on error invalidates the direct rule. -/
namespace Schema
open Chain

def decode : List Interval → List Int → Option (List Int × List Int)
  | [], xs => some ([],xs)
  | _::_, [] => none
  | r::rs, x::xs =>
    if holds r x then (decode rs xs).map (fun (ys,tail) => (x::ys,tail))
    else none

def convert : List Interval → List Int → Option (List Int)
  | [], [] => some []
  | r::rs, x::xs => if holds r x then (convert rs xs).map (x::·) else none
  | _, _ => none

def original (spec : List (Interval × Interval)) (xs : List Int) := do
  let (ys,rest) ← decode (spec.map Prod.fst) xs
  let localValues ← convert (spec.map Prod.snd) ys
  pure (localValues,rest)

theorem direct (spec : List (Interval × Interval)) (xs : List Int)
    (nested : ∀ pair ∈ spec, inside pair.2 pair.1) :
    original spec xs = decode (spec.map Prod.snd) xs := by
  induction spec generalizing xs with
  | nil => rfl
  | cons p ps ih =>
    obtain ⟨wide,narrow⟩ := p
    simp only [List.forall_mem_cons] at nested
    cases xs with
    | nil => rfl
    | cons x xs =>
      have eq := ih xs nested.right
      unfold original at *
      simp only [List.map_cons,decode]
      rw [← eq]
      cases wire : decode (List.map Prod.fst ps) xs with
      | none => simp
      | some q =>
        obtain ⟨ys,rest⟩ := q
        by_cases ok : holds narrow x
        · have valid : holds wide x := widen _ _ x ok nested.left
          cases conv : convert (List.map Prod.snd ps) ys <;> simp [ok,valid,convert,conv]
        · by_cases valid : holds wide x <;> simp [ok,valid,convert]

theorem residual (rs : List Interval) (xs ys tail : List Int)
    (success : decode rs xs = some (ys,tail)) :
    xs = ys ++ tail ∧ ys.length = rs.length := by
  induction rs generalizing xs ys with
  | nil => simp [decode] at success; simp [← success.1, success.2]
  | cons r rs ih =>
    cases xs with
    | nil => simp [decode] at success
    | cons x xs =>
      rw [decode] at success
      split at success
      · cases step : decode rs xs with
        | none => simp [step] at success
        | some p =>
          obtain ⟨vs,rest⟩ := p
          simp [step] at success
          obtain ⟨rfl,rfl⟩ := success
          have tailEq := ih xs vs step
          simp [tailEq]
      · contradiction

/- Early rejection of the label on input [256,1,2] would expose
   [1,2] instead of [] through a caller-owned cursor. -/
theorem failureState :
    let data : List Int := [256,1,2]
    let wire : List Interval := [⟨0,65535⟩,⟨0,65535⟩,⟨0,65535⟩]
    let localWidths : List Interval := [⟨0,255⟩,⟨0,255⟩,⟨0,255⟩]
    decode wire data = some (data, []) ∧ decode localWidths data = none ∧
    data.drop 3 ≠ data.drop 1 := by decide

#print axioms direct
#print axioms residual
#print axioms failureState
end Schema
