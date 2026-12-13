namespace Params
open Checked.Signed

set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

-- The accepted body is straight-line code with read-only FP arguments,
-- fresh AP writes and one final return. Its scalar cells are expressions.
inductive Expr where
  | arg (n : Nat)
  | zero
  | add (l r : Expr)
  | sub (l r : Expr)
  | mul (l r : Expr)
  deriving DecidableEq

open Expr

def value (x : Nat → Int) : Expr → Int
  | .arg i => x i
  | .zero => 0
  | .add a b => value x a + value x b
  | .sub a b => value x a - value x b
  | .mul a b => value x a * value x b

def field (x : Nat → Int) : Expr → Int
  | .arg i => enc (x i)
  | .zero => 0
  | .add a b => enc (field x a + field x b)
  | .sub a b => enc (field x a - field x b)
  | .mul a b => enc (field x a * field x b)

theorem exactField (x : Nat → Int) (e : Expr) :
    field x e = enc (value x e) := by
  induction e with
  | arg | zero => rfl
  | add _ _ a b => simp only [field,value,a,b,forward]
  | sub _ _ a b =>
    simp only [field,value,a,b]
    exact (Int.sub_emod _ _ _).symm
  | mul _ _ a b =>
    simp only [field,value,a,b]
    exact (Int.mul_emod _ _ _).symm

theorem solve (x : Nat → Int) (a b : Expr) (v : Int) :
    (0 ≤ v ∧ v < P ∧ field x a = enc (v + field x b)) ↔ v = field x (.sub a b) := by
  rw [exactField,exactField,exactField,value,backward]

-- This symmetric envelope intentionally handles only pure specializations.
-- A stronger certificate is needed to admit a value exactly at -h.
def radius (n : Int) : Expr → Int
  | .arg _ => n
  | .zero => 0
  | .add a b | .sub a b => radius n a + radius n b
  | .mul a b => radius n a * radius n b

theorem bounds (n : Int) (x : Nat → Int) (hx : ∀ i, -n ≤ x i ∧ x i ≤ n) (e : Expr) :
    -(radius n e) ≤ value x e ∧ value x e ≤ radius n e := by
  induction e with
  | arg i => exact hx i
  | zero => exact ⟨Int.le_refl _,Int.le_refl _⟩
  | add _ _ ha hb | sub _ _ ha hb =>
    simp only [radius,value]
    omega
  | mul a b ha hb =>
    have ap : 0≤radius n a := by omega
    have bp : 0≤radius n b := by omega
    have pos := Int.mul_nonneg ap bp
    apply Signed.corners (value x a) (value x b)
      ⟨-(radius n a),radius n a⟩ ⟨-(radius n b),radius n b⟩
      ⟨-(radius n a * radius n b),radius n a * radius n b⟩ ha hb
    simp only [Signed.rectangle,Signed.inside,Int.neg_mul,Int.mul_neg,Int.neg_neg]
    omega

def within (h n : Int) (e : Expr) : Bool :=
  decide (radius n e<h) && match e with
  | .add a b | .sub a b | .mul a b => within h n a && within h n b
  | _ => true

def typed (h : Int) (x : Nat → Int) (e : Expr) : Prop :=
  (-h ≤ value x e ∧ value x e < h) ∧ match e with
  | .add a b | .sub a b | .mul a b => typed h x a ∧ typed h x b
  | _ => True

theorem safe (h n : Int) (x : Nat → Int) (hx : ∀ i, -n ≤ x i ∧ x i ≤ n)
    (e : Expr) (certificate : within h n e = true) : typed h x e := by
  induction e with
  | arg i =>
    simp [within,radius] at certificate
    have edge := of_decide_eq_true certificate
    have := hx i
    simp only [typed,value]
    exact ⟨by omega,trivial⟩
  | zero =>
    simp [within,radius] at certificate
    have edge := of_decide_eq_true certificate
    simp only [typed,value]
    exact ⟨by omega,trivial⟩
  | add a b ia ib | sub a b ia ib | mul a b ia ib =>
    simp only [within,Bool.and_eq_true,decide_eq_true_eq] at certificate
    rw [typed]
    refine ⟨?_,ia certificate.2.1,ib certificate.2.2⟩
    first | have := bounds n x hx (.add a b); omega
          | have := bounds n x hx (.sub a b); omega
          | have := bounds n x hx (.mul a b); omega

def frame (shared : Bool) : List Expr :=
  let a := arg 0
  let b := arg 1
  let c := arg 2
  let d := arg 3
  let ab := mul a b
  let cd := mul c d
  let bd := mul b d
  let ca := mul c a
  [zero, sub ab cd, add (add (add a b) c) d, sub (mul b c) (mul a d),
   sub bd ca, add (sub ab cd) cd, add (if shared then ca else mul a c) bd]

theorem outputs (shared : Bool) (x : Nat → Int) :
    (frame shared).map (field x) =
      [0, x 0*x 1-x 2*x 3,x 0+x 1+x 2+x 3,x 1*x 2-x 0*x 3,
       x 1*x 3-x 2*x 0, x 0*x 1-x 2*x 3+x 2*x 3,x 0*x 2+x 1*x 3].map enc := by
  cases shared <;> simp only [frame,List.map_cons,List.map_nil,exactField,value,
    Bool.false_eq_true,ite_false,ite_true,Int.mul_comm (x 2) (x 0)]

-- A subtraction can itself fail before cancellation. Once it has succeeded,
-- the added-back term cannot fail if the original product was in range.
theorem cancels (h p q : Int) (fit : -h ≤ p ∧ p<h) :
    -h ≤ p-q+q ∧ p-q+q<h ∧ enc (p-q+q) = enc p := by
  rw [Int.sub_add_cancel]
  exact ⟨fit.1,fit.2,rfl⟩

def component (word scale : Int) := word / scale % 65536 - 32768

def fp (i : Int) : Option Expr :=
  if -6 ≤ i ∧ i ≤ -3 then some (.arg ((i+6).toNat)) else none

def ap (stack : List Expr) (i : Int) : Option Expr :=
  if i < 0 then stack[(-1-i).toNat]? else none

def store (stk : List Expr) (word : Int) : Option Expr := do
  let d := component word 1
  let a := component word 65536
  let b := component word 4294967296
  if word = instr 18506 0 a b then return .mul (← fp a) (← fp b)
  else if word = instr 18474 0 a b then return .add (← fp a) (← fp b)
  else if word = instr 18472 0 a b then return .add (← ap stk a) (← fp b)
  else if word = instr 18480 0 a b then return .add (← ap stk a) (← ap stk b)
  else if word = instr 18480 d 0 b then return .sub (← ap stk d) (← ap stk b)
  else none

def run : Words → List Expr → Option (List Expr)
  | [], _ => none
  | [word], stk => if word = ret then some stk.reverse else none
  | word::v::rest, stk => do
    if word = lit ∧ v = 0 then run rest (.zero::stk)
    else run (v::rest) ((← store stk word)::stk)

def wrapper (start target : Int) (rc : Bool) : Words :=
  let slot := fun x => instr 18442 0 (-1) x
  (if rc then [slot (-7)] else []) ++
    [slot (-6),slot (-5),slot (-4),slot (-3),instr 4356 0 1 1,
     target-(start+(if rc then 5 else 4)),ret]

-- Run over all new body words, checking the complete seven-cell output
-- and the bounds of every stored expression, even unused temporaries.
def certify (h n : Int) (shared : Bool) (words : Words) : Bool :=
  match run words [] with
  | none => false
  | some stk => decide (stk.drop (stk.length-7) = frame shared) && stk.all (within h n)

theorem sound (h n : Int) (shared : Bool) (words : Words)
    (cert : certify h n shared words = true)
    (x : Nat → Int) (hx : ∀ i, -n ≤ x i ∧ x i ≤ n) :
    ∃ stk, run words [] = some stk ∧ stk.drop (stk.length-7) = frame shared ∧
      ∀ e∈stk, typed h x e ∧ field x e = enc (value x e) := by
  unfold certify at cert
  cases eq : run words [] with
  | none => simp [eq] at cert
  | some stk =>
    simp only [eq,Bool.and_eq_true,decide_eq_true_eq,List.all_eq_true] at cert
    exact ⟨stk,rfl,cert.1,fun e mem => ⟨safe h n x hx e (cert.2 e mem),exactField x e⟩⟩

#print axioms sound
#print axioms outputs
#print axioms solve
#print axioms cancels
end Params
