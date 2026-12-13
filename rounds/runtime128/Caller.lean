-- Symbolic replay for the containing functions. The only macro steps
-- summarize u128_safe_divmod sites that separately satisfy Certified.
namespace Checked.Runtime128.Caller
open Translation DivMod Outputs

inductive Shape where
  | divide | chain | guard | rate | both
  deriving DecidableEq

def Shape.guarded : Shape → Bool
  | .guard | .rate | .both => true
  | _ => false

def Shape.width : Shape → Nat
  | .divide => 3
  | .both => 6
  | _ => 4

inductive Value where
  | x | d | z
  | q (n : Nat) | r (n : Nat)
  | num (n : Nat) | rc (offset : Nat) | array (offset : Nat)
  | frame (fp : Nat) | address (pc : Nat) | stop
  | blank
  deriving DecidableEq

open Value

structure Job where
  i : Nat
  lhs : Value
  rhs : Value
  deriving DecidableEq

structure Summary where
  jobs : List Job
  result : List Value
  payload : Option Value
  allocated : Bool
  delta : Nat
  deriving DecidableEq

structure Image where
  words : List Nat
  sites : List Site128
  alloc : Option Nat

structure State where
  -- Most recent word first. FP counts cells below the active frame.
  stack : List Value
  fp : Nat
  jobs : List Job := []
  allocated : Bool := false
  payload : Option Value := none

def start (fn : Shape) : State :=
  let cells := [stop,frame 0] ++ (if fn = .chain then [z] else []) ++ [d,x,rc 0]
  {stack := cells, fp := cells.length}

def State.read (s : State) (ref : Ref) : Option Value := do
  let a : Int := (if ref.fp then s.fp else s.stack.length : Nat) + ref.off
  guard (0 ≤ a ∧ a < s.stack.length)
  s.stack[s.stack.length - 1 - a.toNat]?

def State.push (s : State) (v : Value) := {s with stack := v :: s.stack}

def macroStep (s : State) (site : Site128) : Option State := do
  let i := s.jobs.length
  guard (site.valid ∧ site.idx = 4 * (i : Int))
  guard ((← s.read site.ptr) = rc 0)
  let job := Job.mk i (← s.read site.x) (← s.read site.d)
  let new := {s with stack := [r i,q i] ++ List.replicate 5 blank ++ s.stack,
                      jobs := s.jobs ++ [job]}
  guard ((← new.read site.outPtr) = rc 0)
  return new

def pointerAdd : Value → Nat → Option Value
  | rc i, n => some (rc (i+n))
  | array i, n => some (array (i+n))
  | _, _ => none

-- Every transition checks all three offsets and the complete flags.
-- The only admitted conditional outside the macro tests the argument d.
def replay (img : Image) (fn : Shape) (zero : Bool) : Nat → Nat → State → Option Summary
  | 0, _, _ => none
  | fuel+1, pc, s => do
    let w ← img.words[pc]?
    if let some site := img.sites.find? (fun t => t.pc == pc) then
      guard (¬zero ∧ (img.words.drop pc).take 17 = site.words)
      replay img fn zero fuel (pc+17) (← macroStep s site)
    else
      let a := offset w
      let b := offset (w/65536)
      let c := offset (w/2^32)
      let raw := w/2^48
      let imm := img.words[pc+1]?
      match raw with
      | 519 =>
        guard (fields w 519 (-3) (-1) 1 ∧ pc = 0)
        guard ((← s.read (fp a)) = d)
        let delta ← imm
        replay img fn zero fuel (pc + (if zero then 2 else delta)) s
      | 1031 =>
        guard (fields w 1031 (-1) (-1) 1)
        let n ← imm
        guard (0 < n ∧ n ≤ 64)
        if img.alloc = some pc then
          guard (n = 1 ∧ s.allocated = false)
          replay img fn zero fuel (pc+2) {s.push (array 0) with allocated := true}
        else
          replay img fn zero fuel (pc+2) {s with stack := List.replicate n blank ++ s.stack}
      | 4356 =>
        guard (fields w 4356 0 1 1)
        let call := (s.push (frame s.fp)).push (address (pc+2))
        replay img fn zero fuel (pc+(← imm)) {call with fp := call.stack.length}
      | 8331 =>
        guard (fields w 8331 (-2) (-1) (-1))
        let Value.frame prev ← s.read (fp (-2)) | none
        match ← s.read (fp (-1)) with
        | address dst => replay img fn zero fuel dst {s with fp := prev}
        | stop =>
          guard (prev = 0 ∧ fn.width ≤ s.stack.length)
          return ⟨s.jobs,(s.stack.take fn.width).reverse,s.payload,s.allocated,
            s.stack.length - (start fn).stack.length⟩
        | _ => none
      | 16385 =>
        guard (fields w 16385 a b 0 ∧ s.payload = none)
        guard ((← s.read (ap b)) = array 0)
        replay img fn zero fuel (pc+1) {s with payload := some (← s.read (fp a))}
      | 18470 | 18468 =>
        guard (a = 0 ∧ c = 1)
        let addr ← s.read ⟨raw == 18470,b⟩
        replay img fn zero fuel (pc+2) (s.push (← pointerAdd addr (← imm)))
      | 18450 | 18442 =>
        guard (a = 0 ∧ b = -1)
        replay img fn zero fuel (pc+1) (s.push (← s.read ⟨raw == 18442,c⟩))
      | 18438 =>
        guard (fields w 18438 0 (-1) 1)
        replay img fn zero fuel (pc+2) (s.push (num (← imm)))
      | _ => none

def run (img : Image) (fn : Shape) (zero : Bool) :=
  replay img fn zero 32 0 (start fn)

def panic : Nat := 5420154128225384396790819266608

-- AP tracking is constant across the two outcomes. The panic helpers
-- reserve eight cells before writing the final result.
def advance (fn : Shape) (n : Nat) :=
  (if fn.guarded then max 8 (7*n) else 7*n) + fn.width

def failure (fn : Shape) (n : Nat) : Summary :=
  ⟨[],[rc 0,num 1] ++ (if fn = .both then [num 0,num 0] else []) ++
    [array 0,array 1],some (num panic),true,advance fn n⟩

def second (fn : Shape) : Job := if fn = .chain then ⟨1,q 0,z⟩ else ⟨1,x,d⟩

def success (fn : Shape) (n : Nat) : Summary :=
  let jobs := [Job.mk 0 x d] ++ if n = 2 then [second fn] else []
  let cells := match fn with
    | .divide => [q 0,r 0]
    | .chain => [q 1,r 1,r 0]
    | .guard => [num 0,q 0,r (n-1)]
    | .rate => [num 0,q 0,num 0]
    | .both => [num 0,q 0,num 0,r (n-1),num 0]
  ⟨jobs,rc (4*n)::cells,none,false,advance fn n⟩

def proper (fn : Shape) (n : Nat) : Bool :=
  match fn with
  | .divide | .rate => n == 1
  | .chain => n == 2
  | .guard | .both => n == 1 || n == 2

def Image.valid (img : Image) (fn : Shape) : Bool :=
  let n := img.sites.length
  decide (proper fn n = true ∧ img.sites.all Site128.valid = true ∧
    run img fn false = some (success fn n) ∧
    (fn.guarded = true → run img fn true = some (failure fn n)))

def Inputs (fn : Shape) (a b c : Nat) :=
  a < W ∧ b < W ∧ (b = 0 → fn.guarded = true) ∧ (fn = .chain → 0 < c ∧ c < W)

abbrev Witness := Nat → Trace
abbrev Flags := Nat → Nat

def get (a b c : Nat) (s : Witness) : Value → Nat
  | x => a
  | d => b
  | z => c
  | q i => (s i).q
  | r i => (s i).r
  | _ => 0

def resolve (s : Witness) : Value → Value
  | q i => num (s i).q
  | r i => num (s i).r
  | v => v

def Job.satisfied (a b c : Nat) (s : Witness) (f : Flags) (j : Job) :=
  let lhs := get a b c s j.lhs
  let rhs := get a b c s j.rhs
  typed lhs rhs ∧ constraints lhs rhs (f j.i) (s j.i)

def Runs (out : Summary) (a b c : Nat) (s : Witness) (f : Flags) :=
  ∀ j ∈ out.jobs, j.satisfied a b c s f

def result (out : Summary) (s : Witness) :=
  (out.result.map (resolve s),out.payload,out.allocated)

-- ABI includes the range-check pointer. A widened u256 value is returned
-- low limb first. The right operand is the original unextended u128.
def specification (fn : Shape) (n a b c : Nat) : List Value × Option Value × Bool :=
  if b = 0 then
    ([rc 0,num 1] ++ (if fn = .both then [num 0,num 0] else []) ++
      [array 0,array 1],some (num panic),true)
  else
    let cells := match fn with
      | .divide => [num (a/b),num (a%b)]
      | .chain => [num (a/b/c),num ((a/b)%c),num (a%b)]
      | .guard => [num 0,num (a/b),num (a%b)]
      | .rate => [num 0,num (a/b),num 0]
      | .both => [num 0,num (a/b),num 0,num (a%b),num 0]
    (rc (4*n)::cells,none,false)

def OK (out : Summary) (fn : Shape) (n a b c : Nat) :=
  (∃ s f, Runs out a b c s f) ∧
    ∀ s f, Runs out a b c s f → result out s = specification fn n a b c

theorem failed (fn : Shape) (n a c : Nat) :
    OK (failure fn n) fn n a 0 c := by
  unfold OK
  constructor
  · exact ⟨fun _ => expected 0 1 0,fun _ => 0,by simp [Runs,failure]⟩
  · intro s _ _
    cases fn <;> rfl

theorem split_jobs (fn : Shape) (n a b c : Nat) (s : Witness) (f : Flags) :
    Runs (success fn n) a b c s f ↔
      (typed a b ∧ constraints a b (f 0) (s 0)) ∧
      (n = 2 → (second fn).satisfied a b c s f) := by
  by_cases h : n = 2 <;> simp [Runs,success,h,Job.satisfied,get]

theorem possible (fn : Shape) (n a b c : Nat) (h : Inputs fn a b c) (hb : b ≠ 0) :
    ∃ s f, Runs (success fn n) a b c s f := by
  obtain ⟨ha,hw,_,hc⟩ := h
  have t : typed a b := ⟨ha, Nat.pos_of_ne_zero hb, hw⟩
  have t' : typed (a/b) b := ⟨Nat.lt_of_le_of_lt (Nat.div_le_self a b) ha,t.2⟩
  by_cases k : fn = .chain
  · have u : typed (a/b) c := ⟨t'.1,hc k⟩
    let f : Flags := fun i => if i = 0 then suggestedFlag a b else suggestedFlag (a/b) c
    let s : Witness := fun i => if i = 0 then expected a b (f 0) else expected (a/b) c (f 1)
    refine ⟨s,f,(split_jobs ..).mpr ⟨⟨t,honest _ _ t⟩,?_⟩⟩
    intro _
    rw [k]
    exact ⟨u,honest _ _ u⟩
  · refine ⟨fun _ => expected a b (suggestedFlag a b), fun _ => suggestedFlag a b,
            (split_jobs ..).mpr ⟨⟨t,honest _ _ t⟩,?_⟩⟩
    intro _
    simp only [second,k,↓reduceIte]
    exact ⟨t,honest _ _ t⟩

theorem forced (fn : Shape) (n a b c : Nat) (hb : b ≠ 0) (hn : proper fn n = true)
    (s : Witness) (f : Flags) (h : Runs (success fn n) a b c s f) :
    result (success fn n) s = specification fn n a b c := by
  obtain ⟨⟨t,h₀⟩,other⟩ := (split_jobs ..).mp h
  have e := ((exact_trace _ _ _ _ t).mp h₀).2
  have choices : n = 1 ∨ n = 2 := by
    cases fn <;> simp [proper] at hn <;> omega
  unfold specification
  rw [ite_eq_right hb]
  rcases choices with rfl|rfl
  · cases fn <;> simp [proper] at hn <;> simp [result,success,resolve,e,expected]
  · obtain ⟨t',h₁⟩ := other rfl
    have e' := ((exact_trace _ _ _ _ t').mp h₁).2
    cases fn <;> simp [proper] at hn <;>
      simp [second,get,e,expected] at e' <;>
      simp [result,success,resolve,e',e,expected]

def Complete (img : Image) (fn : Shape) : Prop :=
  (∀ site ∈ img.sites, Certified site) ∧
  ∀ a b c, Inputs fn a b c →
    ∃ out, run img fn (decide (b = 0)) = some out ∧ OK out fn img.sites.length a b c

theorem complete (img : Image) (fn : Shape) (h : img.valid fn) : Complete img fn := by
  simp only [Image.valid,decide_eq_true_eq,List.all_eq_true] at h
  obtain ⟨n,sites,nonzero,zero⟩ := h
  refine ⟨fun s hs => certify s (sites s hs),?_⟩
  intro a b c inputs
  by_cases hb : b = 0
  · subst b
    exact ⟨_,zero (inputs.2.2.1 rfl),failed ..⟩
  · rw [decide_eq_false hb]
    exact ⟨_,nonzero,possible _ _ _ _ _ inputs hb,forced _ _ _ _ _ hb n⟩

#print axioms complete
-- Compare externally visible values while accounting separately for
-- the number of range checks and AP change at each compilation.
def observable (out : List Value × Option Value × Bool) := (out.1.tail,out.2)

def returns (img : Image) (fn : Shape) (a b c : Nat) (obs : List Value × Option Value × Bool) :=
  ∃ out s f, run img fn (decide (b = 0)) = some out ∧ Runs out a b c s f ∧
    observable (result out s) = obs

theorem semantics (img : Image) (fn : Shape) (checked : Complete img fn)
    (a b c : Nat) (h : Inputs fn a b c) (obs : List Value × Option Value × Bool) :
    returns img fn a b c obs ↔ observable (specification fn 0 a b c) = obs := by
  obtain ⟨out,code,⟨s,f,runOK⟩,forcedOut⟩ := checked.2 a b c h
  have ignore : observable (specification fn img.sites.length a b c) =
      observable (specification fn 0 a b c) := by
    unfold specification
    split <;> rfl
  constructor
  · rintro ⟨out',s',f',code',valid,visible⟩
    rw [code] at code'
    cases code'
    rw [← ignore,← forcedOut s' f' valid]
    exact visible
  · intro matchOut
    exact ⟨out,s,f,code,runOK,by rw [forcedOut s f runOK,ignore,matchOut]⟩

theorem equivalent (fn : Shape) (left right : Image)
    (l : Complete left fn) (r : Complete right fn) :
    ∀ a b c, Inputs fn a b c →
      ∀ obs, returns left fn a b c obs ↔ returns right fn a b c obs := by
  intro a b c h obs
  rw [semantics left fn l _ _ _ h,semantics right fn r _ _ _ h]

#print axioms equivalent
end Checked.Runtime128.Caller
