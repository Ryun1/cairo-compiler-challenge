namespace Checked.Borrow
open Checked.Reduction

-- The CASM assertion x = z + d defines a fresh field residue z. A
-- nonzero flag selects z itself. The zero branch checks z+2^128.
def Step (x d z flag cell : Nat) :=
  (z < P ∧ x = (z+d)%P) ∧
  cell = (if flag ≠ 0 then z else (z+W)%P) ∧ cell < W

def witness (x d : Nat) := if d ≤ x then x-d else W+x-d

theorem borrow (x d z flag cell : Nat) (hx : x<W) (hd : d<W) :
    Step x d z flag cell ↔
    z = Checked.Difference.sub x d ∧ (flag ≠ 0 ↔ d ≤ x) ∧ cell = witness x d := by
  have big : 2*W < P := by decide
  unfold Step
  rw [Checked.Difference.recover x d z (by omega) (by omega)]
  unfold Checked.Difference.sub witness
  by_cases low : d ≤ x
  · have eq : (x-d+W)%P = x-d+W := Nat.mod_eq_of_lt (by omega)
    by_cases choice : flag = 0 <;> simp [low,choice] <;> rintro rfl <;> omega
  · have eq : (P-(d-x)+W)%P = W+x-d := by
      rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega
    by_cases choice : flag = 0 <;> simp [low,choice] <;> rintro rfl <;> omega

abbrev Result := Option Nat × List Nat

def run : Nat → List Nat → Result
  | x, [] => (some x,[])
  | x, d::ds =>
    if d ≤ x then
      let rest := run (x-d) ds
      (rest.1,(x-d)::rest.2)
    else (none,[W+x-d])

def Trace : Nat → List Nat → Result → Prop
  | x, [], out => out = (some x,[])
  | x, d::ds, out => ∃ z flag cell, Step x d z flag cell ∧
    if flag ≠ 0 then ∃ rest, Trace z ds rest ∧ out=(rest.1,cell::rest.2)
    else out=(none,[cell])

theorem exact (x : Nat) (ds : List Nat) (out : Result)
    (hx : x<W) (hd : ∀ d ∈ ds, d<W) :
    Trace x ds out ↔ out = run x ds := by
  induction ds generalizing x out with
  | nil => rfl
  | cons d ds ih =>
    have head : d<W := hd d (by simp)
    have tail : ∀ a ∈ ds, a<W := fun a ha => hd a (by simp [ha])
    simp only [Trace,borrow _ _ _ _ _ hx head,run]
    by_cases fit : d ≤ x
    · have next := ih (x-d) (run (x-d) ds) (by omega) tail
      simp only [fit,ite_true,Checked.Difference.sub,witness]
      constructor
      · rintro ⟨_,flag,_,⟨rfl,choice,rfl⟩,exit⟩
        rw [ite_eq_left (choice.mpr trivial)] at exit
        obtain ⟨rest,trace,out⟩ := exit
        exact ((ih (x-d) rest (by omega) tail).mp trace) ▸ out
      · intro ok
        exact ⟨x-d,1,x-d,⟨rfl,by simp,rfl⟩,by
          rw [ite_eq_left (by decide : (1:Nat) ≠ 0)]
          exact ⟨_,next.mpr rfl,ok⟩⟩
    · simp only [fit,ite_false,Checked.Difference.sub,witness]
      constructor
      · rintro ⟨_,flag,_,⟨rfl,choice,rfl⟩,exit⟩
        rw [ite_eq_right choice.mp] at exit
        exact exit
      · intro ok
        exact ⟨_,0,_,⟨rfl,by simp,rfl⟩,by simpa⟩

theorem amount (x : Nat) (ds : List Nat) :
    (run x ds).1 = if ds.sum ≤ x then some (x-ds.sum) else none := by
  induction ds generalizing x with
  | nil => simp [run]
  | cons d ds ih =>
    have repl : (if (d::ds).sum ≤ x then some (x-(d::ds).sum) else none) =
        (if d+ds.sum ≤ x then some (x-(d+ds.sum)) else none) :=
      congrArg (fun y => if y ≤ x then some (x-y) else none) List.sum_cons
    rw [run,repl]
    by_cases fit : d ≤ x
    · by_cases paid : d + ds.sum ≤ x
      · have rem : ds.sum ≤ x-d := by omega
        simp only [ite_eq_left fit,ih,ite_eq_left rem,ite_eq_left paid]
        congr 1
        omega
      · have rem : ¬ ds.sum ≤ x-d := by omega
        simp only [ite_eq_left fit,ih,ite_eq_right rem,ite_eq_right paid]
    · have unpaid : ¬ d + ds.sum ≤ x := by omega
      simp only [ite_eq_right fit,ite_eq_right unpaid]

theorem combined (x : Nat) (ds : List Nat) (hx : x<W) (h : ds.sum<W) (out : Result) :
    Trace x [ds.sum] out ↔ out=((run x ds).1,[witness x ds.sum]) := by
  rw [exact _ _ _ hx (by simpa),amount]
  simp only [run,witness]
  split <;> rfl

#print axioms borrow
#print axioms exact
#print axioms combined
end Checked.Borrow

namespace Checked.Borrow
open Checked.Reduction
open Checked.Difference (instr Words)

theorem grouped (x : Nat) (groups : List (List Nat)) :
    (run x (groups.map List.sum)).1 = (run x groups.flatten).1 := by
  have h : (groups.map List.sum).sum = groups.flatten.sum := by
    induction groups with
    | nil => rfl
    | cons g gs ih => simp [ih]
  rw [amount,amount,h]

-- Every prefix of a nonnegative subtotal fits whenever the total does.
theorem total (x : Nat) (ds : List Nat) (h : x + ds.sum < W) :
    ds.foldl (fun a d => (a+d)%P) x = x + ds.sum := by
  induction ds generalizing x with
  | nil => simp
  | cons d ds ih =>
    have big : W < P := by decide
    rw [List.sum_cons] at h
    rw [List.foldl_cons, Nat.mod_eq_of_lt (by omega), ih _ (by omega), List.sum_cons]
    omega

def adds (rc : Int) : List Nat → Words
  | a::b::ds => instr 18474 0 (rc+1+a) (rc+1+b) ::
      ds.map (fun (i : Nat) => instr 18472 0 (-1) (rc+1+i))
  | _ => []

def bump := instr 1031 (-1) (-1) 1
def jmp := instr 263 (-1) (-1) 1
def lit := instr 18438 0 (-1) 1
def ret := instr 8331 (-2) (-1) (-1)
def call := instr 4356 0 1 1
def copy (i : Int) := instr 18450 0 (-1) i

def blocks (rc : Int) (idx : Nat) : List (List Nat) → Words
  | [] => []
  | g::gs =>
    let prefixCode := adds rc g
    let src := if idx = 0 then rc+1 else -1-(prefixCode.length : Int)
    let op := if prefixCode.isEmpty then
        instr (if idx = 0 then 18473 else 18472) src 1 (rc+1+g.headD 0)
      else instr (if idx = 0 then 18481 else 18480) src 1 (-1)
    let check := instr 16386 (-1) rc idx
    let jump := match gs with
      | [] => 13
      | [next] => 26+((adds rc next).length : Int)
      | _ => 41
    prefixCode ++ [op,instr 2566 (-1) (-1) 1,7,instr 18468 0 (-1) 1,W,
                   check,jmp,jump,check] ++ blocks rc (idx+1) gs

def image (arity : Nat) (groups : List (List Nat)) : Words :=
  let rc := -((arity:Int)+3)
  let advance := instr 18470 0 rc 1
  let n := groups.length
  let shift : Int := if n = 1 then 9 else 10
  let shared := [call,8,copy (-9)]
  let failure := match groups with
    | [_,last] =>
       [advance,2,jmp,6,bump,2+((adds rc last).length : Int),advance,1] ++ shared
    | [_,_,_] =>
       [advance,3,jmp,12,bump,2,advance,2,jmp,6,bump,4,advance,1] ++ shared
    | _ => [call,9,advance,1]
  blocks rc 0 groups ++
    [bump,shift,advance,n,lit,0,copy (-shift-3),lit,0,ret] ++ failure ++
    [lit,1,copy (-4),copy (-4),ret,lit,Checked.Difference.panic,call,3,ret,
     bump,1,instr 16385 (-3) (-1) 0,copy (-1),instr 18468 0 (-2) 1,1,ret]

#print axioms grouped
#print axioms total
end Checked.Borrow
