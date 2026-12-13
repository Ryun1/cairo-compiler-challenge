import Std

namespace Guard

abbrev R : Nat := 2^128
abbrev P : Nat := 2^251 + 17 * 2^192 + 1

-- b is the exclusive upper bound or the inclusive lower bound. For a
-- comparison k < x the compiler supplies b = k+1, using checked addition.
inductive Direction where | up | down
  deriving DecidableEq

-- The two equations are for one range-check cell r on the chosen branch.
-- The prover may try either branch independently of the actual CASM hint.
def cert (lt : Bool) (x b r : Nat) : Prop :=
  r < R ∧ if lt then r = (x + (R-b)) % P else x = (r + b) % P

theorem split_exact (lt : Bool) (x b r : Nat) (hx : x < R) (hb : b ≤ R) :
    cert lt x b r ↔ (lt = true ↔ x < b) ∧
      r = (if lt then x + (R-b) else x-b) := by
  have hp : R+R < P := by decide
  cases lt
  · simp only [cert, Bool.false_eq_true, ite_false, false_iff]
    constructor
    · rintro ⟨hr, h⟩
      rw [Nat.mod_eq_of_lt (by omega)] at h
      omega
    · rintro ⟨_,hr⟩
      rw [Nat.mod_eq_of_lt (by omega)]
      omega
  · simp [cert, Nat.mod_eq_of_lt (show x+(R-b)<P by omega)]
    omega

-- CASM compares the field difference with 2^128. Use the natural-number
-- representative of field subtraction even when the difference is negative.
theorem hint (x b : Nat) (hx : x < R) (hb : b ≤ R) :
    R ≤ (x + P - b) % P ↔ x < b := by
  have hp : R+R < P := by decide
  by_cases h : x < b
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
    omega

def choose (d : Direction) (lt : Bool) := if d = .up then lt else !lt

def result (d : Direction) (x b : Nat) : Nat :=
  match d with
  | .up => if x < b then x+1 else x
  | .down => if b ≤ x then x-1 else x

-- Model the two return paths and the field equation for the updated cell.
def writes (d : Direction) (lt : Bool) (x y : Nat) : Prop :=
  y < P ∧ if choose d lt then
    match d with
    | .up => y = (x+1) % P
    | .down => x = (y+1) % P
  else y = x

theorem one_step (d : Direction) (x b limit y : Nat) (hx : x ≤ limit)
    (hb : 0 < b ∧ b ≤ limit) (small : limit < R) :
    (∃ lt r, cert lt x b r ∧ writes d lt x y) ↔
      y = result d x b ∧ y ≤ limit := by
  have hp : R+R < P := by decide
  have he (lt : Bool) (r : Nat) := split_exact lt x b r (by omega) (by omega)
  constructor
  · rintro ⟨lt,r,hc,hy⟩
    have hl := ((he lt r).mp hc).1
    cases d <;> cases lt <;>
      simp [writes, choose, result, Nat.mod_eq_of_lt (show x+1<P by omega)] at hy hl ⊢
    all_goals split <;> try omega
    obtain ⟨hy,h⟩ := hy
    by_cases h' : y+1 < P
    · rw [Nat.mod_eq_of_lt h'] at h
      omega
    · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)] at h
      omega
  · rintro ⟨hy,hl⟩
    refine ⟨decide (x<b),if decide (x<b) then x+(R-b) else x-b, ?_, ?_⟩
    · rw [he]
      simp
    · cases d <;> by_cases h : x < b <;>
        have h' : (b ≤ x) ↔ ¬ (x < b) := by omega
      all_goals
        simp [writes, choose, result, h', h, Nat.mod_eq_of_lt (show x+1<P by omega),
              Nat.mod_eq_of_lt (show y+1<P by omega)] at hy ⊢ <;> omega

-- The loop body may return new state, append to a log or fail. Fuel counts
-- source iterations, independently of the actual cost used for VM metering.
inductive Outcome (S E : Type)
  | done (x : Nat) (s : S)
  | panic (e : E)
  | timeout

def loop (step : Nat → Nat) (body : Nat → S → Except E S) :
    Nat → Nat → S → Outcome S E
  | 0, _, _ => .timeout
  | n+1, x, s =>
    if step x = x then .done x s else
    match body x s with
    | .error e => .panic e
    | .ok next => loop step body n (step x) next

theorem all_iterations (d : Direction) (b limit : Nat)
    (hb : 0 < b ∧ b ≤ limit) (small : limit < R)
    (body : Nat → S → Except E S) (step : Nat → Nat)
    (valid : ∀ x, x ≤ limit → ∃ lt r, cert lt x b r ∧ writes d lt x (step x))
    (n x : Nat) (s : S) (hx : x ≤ limit) :
    loop step body n x s = loop (fun t => result d t b) body n x s := by
  induction n generalizing x s with
  | zero => rfl
  | succ n ih =>
    obtain ⟨eq,le⟩ := (one_step d x b limit (step x) hx hb small).mp (valid x hx)
    rw [loop,loop,← eq]
    split
    · rfl
    · cases body x s with
      | error => rfl
      | ok t => exact ih _ t le

#print axioms split_exact
#print axioms hint
#print axioms one_step
#print axioms all_iterations
end Guard

namespace Guard

theorem complete (d : Direction) (x b limit : Nat) (hx : x ≤ limit)
    (hb : 0 < b ∧ b ≤ limit) (small : limit < R) :
    ∃ lt r, cert lt x b r ∧ writes d lt x (result d x b) := by
  rw [one_step d x b limit _ hx hb small]
  refine ⟨rfl, ?_⟩
  cases d <;> simp only [result] <;> split <;> omega

-- Exact instruction template. The manually reviewed interpretation maps
-- fp-3 to x and fp-4 to the range-check pointer. Both returns advance that
-- pointer by one, write the two zero success cells and return one value.
-- PCs are CASM word offsets. The taken edge is the updating edge.
def render (d : Direction) (b : Nat) : List String :=
  let diff := "(memory[fp + -3] + -" ++ toString b ++ ") % PRIME"
  let hintText := if d = .up then toString R ++ " <= " ++ diff else diff ++ " < " ++ toString R
  let ge := "[fp + -3] = [ap + 0] + " ++ toString b ++ ", ap++;"
  let lt := "[ap + 0] = [fp + -3] + " ++ toString (R-b) ++ ", ap++;"
  let update := if d = .up then "[ap + 0] = [fp + -3] + 1, ap++;"
    else "[fp + -3] = [ap + 0] + 1, ap++;"
  ["%{ memory[ap + 0] = " ++ hintText ++ " %}",
   "jmp rel 7 if [ap + 0] != 0, ap++; // 0",
   (if d = .up then ge else lt) ++ " // 2",
   "[ap + -1] = [[fp + -4] + 0]; // 4",
   "jmp rel 14; // 5",
   (if d = .up then lt else ge) ++ " // 7",
   "[ap + -1] = [[fp + -4] + 0]; // 9",
   "[ap + 0] = [fp + -4] + 1, ap++; // 10",
   "[ap + 0] = 0, ap++; // 12",
   "[ap + 0] = 0, ap++; // 14",
   update ++ " // 16",
   "ret; // 18",
   "[ap + 0] = [fp + -4] + 1, ap++; // 19",
   "[ap + 0] = 0, ap++; // 21",
   "[ap + 0] = 0, ap++; // 23",
   "[ap + 0] = [fp + -3], ap++; // 25",
   "ret; // 26"]

#print axioms complete
end Guard
