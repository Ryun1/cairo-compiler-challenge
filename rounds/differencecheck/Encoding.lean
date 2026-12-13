namespace Checked.Difference
open Checked.Reduction

-- A subtraction is emitted backwards. It constrains a fresh canonical
-- word z via x = z + d (mod P). The two cases below do not presume
-- that the mathematical running balance stays nonnegative.
def sub (x d : Nat) := if d ≤ x then x-d else P-(d-x)

theorem recover (x d z : Nat) (hx : x < P) (hd : d < P) :
    (z < P ∧ x = (z+d)%P) ↔ z = sub x d := by
  unfold sub
  constructor
  · rintro ⟨hz,h⟩
    by_cases hlt : z+d<P
    · rw [Nat.mod_eq_of_lt hlt] at h
      split <;> omega
    · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)] at h
      split <;> omega
  · intro hz
    split at hz
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega

def panic : Nat := "u256_sub Overflow".toList.foldl (fun x c => x*256+c.toNat) 0

inductive Output where
  | ok (lo hi : Nat) (cells : List Nat)
  | err (message : Nat) (cells : List Nat)
  deriving DecidableEq

def err (q r : Nat) := Output.err panic [q,r,if q=A then r+(W-1) else q+(W-A)]

-- Path includes all three checks on the division branch and the
-- impossible assertion reached if its quotient is zero.
inductive Path (v flag : Nat) : Output → Prop where
  | narrow : flag ≠ 0 → v < W → Path v flag (.ok v 0 [v])
  | wide : flag = 0 → overflow v q r → Path v flag (err q r)

def expected (v : Nat) :=
  if v<W then Output.ok v 0 [v] else err (v/W) (v%W)

theorem limbs (h : overflow v q r) : v/W=q ∧ v%W=r := by
  obtain ⟨_,_,hr,eq⟩ := (overflow_spec ..).mp h
  apply (Nat.div_mod_unique (by decide : 0<W)).mpr
  rw [Nat.mul_comm] at eq
  omega

theorem split_exact (v flag : Nat) (hv : v<P) (out : Output) :
    Path v flag out ↔ (flag ≠ 0 ↔ v<W) ∧ out = expected v := by
  constructor
  · intro h
    cases h with
    | narrow hf lt => simp [hf,lt,expected]
    | wide hf proof =>
      have big := (overflow_iff v hv).mp ⟨_,_,proof⟩
      obtain ⟨hq,hr⟩ := limbs proof
      simp [hf,expected,Nat.not_lt.mpr big,hq,hr]
  · rintro ⟨choice,rfl⟩
    unfold expected
    split
    · exact .narrow (choice.mpr (by assumption)) (by assumption)
    · obtain ⟨q,r,proof⟩ := (overflow_iff v hv).mpr (by omega)
      obtain ⟨hq,hr⟩ := limbs proof
      rw [hq,hr]
      exact .wide (by omega) proof

def Trace : Nat → List Nat → Nat → Nat → Output → Prop
  | x, [], v, flag, out => v=x ∧ Path v flag out
  | x, d::ds, v, flag, out => ∃ z, (z<P ∧ x=(z+d)%P) ∧ Trace z ds v flag out

theorem exact_trace (x v flag : Nat) (ds : List Nat) (out : Output)
    (hx : x<P) (hd : ∀ d ∈ ds, d<P) :
    Trace x ds v flag out ↔ v=ds.foldl sub x ∧ (flag ≠ 0 ↔ v<W) ∧ out=expected v := by
  induction ds generalizing x with
  | nil =>
    simp only [Trace,List.foldl_nil]
    by_cases h : v=x
    · rw [split_exact _ _ (by omega)]
    · simp [h]
  | cons d ds ih =>
    have small : d<P := hd d (by simp)
    have hz : sub x d < P := ((recover x d (sub x d) hx small).mpr rfl).1
    simp only [Trace,recover x d _ hx small,exists_eq_left,List.foldl_cons]
    exact ih _ hz (fun y h => hd y (by simp [h]))

-- Exact encoded words before field normalization of signed immediates.
abbrev Words := List Int

def instr (flags a b c : Int) :=
  flags*2^48 + (c+32768)*2^32 + (b+32768)*2^16 + (a+32768)

def frame (rc : Int) : Words :=
  let ret := instr 8331 (-2) (-1) (-1)
  let lit := instr 18438 0 (-1) 1
  let call := instr 4356 0 1 1
  let bump := instr 1031 (-1) (-1) 1
  let cell := instr 18450 0 (-1) (-4)
  [instr 2566 0 (-1) 1,22,
   instr 18434 3 rc 0,instr 18434 3 rc 1,
   instr 18500 (-2) 1 1,W,instr 18480 (-5) (-3) 1,
   instr 18468 (-3) (-1) 1,-(A:Int),instr 518 (-4) (-1) 1,6,
   instr 16420 (-3) (-1) 1, (W:Int)-1,instr 263 (-1) (-1) 1,4,
   instr 16420 (-3) (-2) 1,(W:Int)-A,instr 16386 (-3) rc 2,
   instr 518 (-2) (-1) 1,15,instr 16423 (-1) (-1) 1,1,
   instr 16386 (-2) rc 0,bump,13,instr 18470 0 rc 1,1,lit,0,
   instr 18450 0 (-1) (-17),lit,0,ret,
   call,9,instr 18470 0 rc 1,3,lit,1,cell,cell,ret,
   lit,panic,call,3,ret,bump,1,instr 16385 (-3) (-1) 0,
   instr 18450 0 (-1) (-1),instr 18468 0 (-2) 1,1,ret]

def words (arity : Nat) (charges : List Nat) : Words :=
  let rc := -((arity:Int)+3)
  match charges with
  | [] => []
  | d::ds => instr 18473 (rc+1) 0 (rc+1+d) ::
     (ds.map (fun (i : Nat) => instr 18472 (-1) 0 (rc+1+i))) ++ frame rc

#print axioms exact_trace
end Checked.Difference
