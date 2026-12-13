namespace Checked.Reduction
set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

-- All words are read before field relocation. In particular a negative
-- jump displacement and the signed subtraction constant stay signed.
def op (flags : Nat) (a b c : Int) : Int :=
  flags*2^48 + (c+32768)*2^32 + (b+32768)*65536 + (a+32768)

-- For a header gate the builtin pointer is FP-7. The loop's exit
-- check reads its pointer at AP-8, adjusted for AP changes on each arm.
def rc (frame inc : Bool) (dst : Int) (delta idx : Nat) : Int :=
  op (16384 + 2*frame.toNat + 2048*inc.toNat) dst
    (if frame then -7 else -8-(delta : Int)) idx

-- K=2 linear split, its three RC accesses, maximal-limb exclusion
-- and fail instruction, followed by the two RC accesses on success.
def narrow (t pc reject idx : Nat) (frame : Bool) (x : Int) : List Int :=
  [op 2566 0 (-1) 1,18, op 18468 (x-1) 0 1,t,
   op 18500 2 0 1,A,op 18480 (-2) 1 0,
   rc frame true (-1) 4 idx,op 18468 0 (-2) 1, (W : Int)-B t,
   rc frame true (-1) 6 (idx+1),rc frame false (-5) 7 (idx+2),
   op 16420 (-5) (-1) 1,(W : Int)-1,
   op 518 (-1) (-1) 1,(reject : Int)-pc-14,op 16423 (-1) (-1) 1,1,
   rc frame false (x-1) 1 idx,op 18468 0 (x-1) 1,(W : Int)-t,
   rc frame false (-1) 2 (idx+1)]

def wide (pc reject idx : Nat) (frame : Bool) (x : Int) : List Int :=
  [op 2566 0 (-1) 1,22,rc frame true 3 1 idx,rc frame true 3 2 (idx+1),
   op 18500 (-2) 1 1,W,op 18480 (x-4) (-3) 1,
   op 18468 (-3) (-1) 1,-(A : Int),op 518 (-4) (-1) 1,6,
   op 16420 (-3) (-1) 1,(W : Int)-1,op 263 (-1) (-1) 1,4,
   op 16420 (-3) (-2) 1,(W : Int)-A,rc frame false (-3) 6 (idx+2),
   op 518 (-2) (-1) 1,(reject : Int)-pc-18,op 16423 (-1) (-1) 1,1,
   rc frame false (x-1) 1 idx]

def checkCast (t pc reject idx : Nat) (frame : Bool) (x : Int) :=
  if t=W then wide pc reject idx frame x else narrow t pc reject idx frame x

structure Image where
  elem : Nat
  t : Nat
  start : Nat
  lengthFail : Nat
  boundFail : Nat
  gasFail : Nat
  overflow : Nat
  firstCredit : Nat
  charge : Nat
  laterCredit : Nat
  words : List Int

-- The span tail is materialized at AP and AP+1. The following field
-- assertion gives AP+2 = end - (start+1) before either cast.
def save : List Int :=
  [op 18470 0 (-5) 1,1,op 18442 0 (-1) (-4),op 18480 (-1) 0 (-2)]

-- The count at AP-3 is the original difference after the two success
-- RC accesses. Store its product, then add the first checked sum.
def estimateCode (elem : Nat) : List Int :=
  [op 18500 0 (-3) 1,(elem : Int)-1,op 18480 0 (-7) (-1)]

def load (img : Image) : List Int :=
  let d : Int := if img.t=W then 1 else 0
  [op 18470 0 (-7) 1,6-d,op 18468 0 (-16+2*d) 1,img.firstCredit,
   op 18450 0 (-1) (-11+d),op 18450 0 (-1) (-11+d),op 18450 0 (-1) (-14+d)]

def meter (img : Image) (pc : Nat) : List Int :=
  [op 2566 0 (-1) 1,7,op 18468 0 (-5) 1,(W : Int)-img.charge,op 16384 (-1) (-7) 0,
   op 263 (-1) (-1) 1,(img.gasFail : Int)-pc-5,
   op 18468 (-5) 0 1,img.charge,op 16384 (-1) (-7) 0]

-- At the header the top five cells are RC, gas, start, end, sum.
-- At PC+10, AP advanced by two. The empty branch skips to PC+26.
-- Otherwise read one item, advance the cursor, store the field sum
-- and jump back to the same metered header.
def hot (img : Image) : List Int :=
  [op 18480 (-4) 0 (-5),op 518 (-1) (-1) 1,4,op 263 (-1) (-1) 1,13,
   op 18432 0 (-6) 0,op 18468 0 (-9) 1,1,op 18468 0 (-4) 1,img.laterCredit,
   op 18468 0 (-9) 1,1,op 18450 0 (-1) (-9),op 18480 0 (-9) (-5),
   op 263 (-1) (-1) 1,-24]

def Image.expected (img : Image) :=
  let test := img.start+29
  let header := test + (if img.t=W then 23 else 22) + 7
  save ++ narrow cap (img.start+4) img.lengthFail 2 true (-1) ++
    estimateCode img.elem ++ checkCast img.t test img.boundFail 4 true (-1) ++
    load img ++ meter img header ++ hot img ++
    checkCast img.t (header+26) img.overflow 1 false (-4)

def Image.valid (img : Image) : Bool :=
  decide (0 < img.elem ∧ img.elem < img.t ∧ 0 < img.t ∧ (img.t ≤ cap ∨ img.t = W) ∧
    0 < img.charge ∧ img.charge < W ∧ img.laterCredit < W ∧ img.firstCredit < W ∧
    img.words = img.expected)

-- This pairs exact template matching with the mathematical proof.
-- Hand translation of the templates to field constraints is reviewed
-- separately from the kernel. No full CPU refinement is assumed.
def Certificate (img : Image) : Prop :=
  img.words = img.expected ∧
  ∀ (s e acc f g : Nat) (xs : List Nat),
    s<P → e<P → Complete e s xs.length → acc<img.t →
    (∀ v ∈ xs, v<img.elem) → Gates img.t img.elem acc (distance s e) f g →
    promoted img.t acc f g xs = source img.t acc xs ∧
      (fast f g → Fits img.t acc xs ∧
        ∀ flag, permits img.t (field acc xs) flag → flag ≠ 0)

theorem certificate (img : Image) (ok : img.valid) : Certificate img := by
  simp only [Image.valid,decide_eq_true_eq] at ok
  obtain ⟨_,widen,positive,lim,_,_,_,_,code⟩ := ok
  refine ⟨code,?_⟩
  intro s e acc f g xs hs he pop ha hx gates
  have ht : width img.t := Or.imp_left (fun h => ⟨positive,h⟩) lim
  obtain ⟨safe,result⟩ := promote _ _ _ _ _ _ _ _ hs he pop ht widen ha hx gates
  refine ⟨result,fun h => ⟨safe h,?_⟩⟩
  intro flag chosen
  obtain ⟨lt,eq,_⟩ := safe h xs [] (by simp)
  have max := width_le _ ht
  have big : W<P := by decide
  have hp : field acc xs < P := by omega
  have test := (admissible _ _ _ ht hp).mp chosen
  omega

#print axioms certificate
end Checked.Reduction
