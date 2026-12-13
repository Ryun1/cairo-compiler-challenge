namespace Endpoint
open Checked.Signed

-- Exactly one possible result beyond the signed interval. No assumption
-- that later code ignores the wrapped value or converts it into a panic.
def One (upper : Bool) (h z : Int) :=
  if upper then -h≤z ∧ z≤h else -h-1≤z ∧ z<h

def boundary (upper : Bool) (h : Int) := if upper then h else -h-1

def regular (h z a b : Int) : Int × Int :=
  if a≠0 then (0,enc z)
  else if b≠0 then (2,enc (z-2*h)) else (1,enc (z+2*h))

def trim (upper : Bool) (h z : Int) : Int × Int :=
  if enc (z-boundary upper h) = 0 then
    if upper then (2,enc (-h)) else (1,enc (h-1))
  else (0,enc z)

theorem oneBit (p q h : Int) (wide : -h≤p ∧ p<h) :
    (0≤q ∧ q≤1 → One true h (p+q) ∧ One false h (p-q)) ∧
    (-1≤q ∧ q≤0 → One false h (p+q) ∧ One true h (p-q)) := by
  simp only [One,ite_true,Bool.false_eq_true,ite_false]
  omega

theorem dot (x y u v n h : Int) (pos : 2≤n) (width : h=2*(n*n))
    (a : Monomial.fit n x) (b : Monomial.fit n y)
    (c : Monomial.fit n u) (d : Monomial.fit n v) :
    One true h (x*y+u*v) :=
  (Monomial.envelopes _ _ _ _ (Monomial.rectangle x y n pos a b)
    (Monomial.rectangle u v n pos c d) (by omega) width).2.2.2.2.2.1

theorem test (upper : Bool) (h z : Int) (width : 0<h ∧ 2*h≤W)
    (ok : One upper h z) : enc (z-boundary upper h)=0 ↔ z=boundary upper h := by
  have big : 4*W<P := by decide
  have both : -2*W ≤ z-boundary upper h ∧ z-boundary upper h < 2*W := by
    unfold One at ok
    unfold boundary
    cases upper <;> simp at * <;> omega
  rw [small _ both]
  split <;> omega

theorem wrapped (upper : Bool) (h z a b : Int) (width : 0<h ∧ 2*h≤W)
    (ok : One upper h z) (valid : Admitted z h a b) :
    regular h z a b = trim upper h z := by
  have both : -2*h≤z ∧ z<2*h := by
    cases upper <;> simp [One] at ok <;> omega
  obtain ⟨normal,bounds⟩ := (Resolve.branch z h a b width both).mp valid
  unfold regular trim
  simp only [test _ _ _ width ok]
  cases upper <;> by_cases ha : a=0 <;> by_cases hb : b=0 <;>
    simp [boundary,One,ha,hb] at *
  all_goals
    first | omega | (split <;> first | rfl | omega | (congr 2; omega))

-- Always return an explicit status and the wrapped signed result.
-- The ordinary wrapper also returns the updated RC pointer.
def compute (products subtract : Bool) : Words :=
  if products then [instr 18506 0 (-6) (-5),instr 18506 0 (-4) (-3),instr 18480 0 (-2) (-1)]
  else if subtract then [instr 18473 (-4) 0 (-3)] else [instr 18474 0 (-4) (-3)]

def candidate (products subtract upper : Bool) (h : Int) : Words :=
  compute products subtract ++
    [instr 18468 (-1) 0 1,boundary upper h,instr 518 (-1) (-1) 1,7,
     lit,if upper then 2 else 1,lit,if upper then -h else h-1,ret,
     lit,0,copy (-3),ret]

def prior (products subtract : Bool) (h : Int) : Words :=
  let full := 2*h==W
  let count := if full then 1 else 2
  let offset := if products then -7 else -5
  let check := instr 16386 (-1) offset
  let next := instr 18470 0 offset 1
  let decideBranch := instr 2566 0 (-1) 1
  let jump := instr 263 (-1) (-1) 1
  let more := if full then [instr 1031 (-1) (-1) 1,1] else [instr 18468 0 (-3) 1,W-h,check 1]
  compute products subtract ++
    [decideBranch,14,decideBranch,7,
     instr 18468 0 (-3) 1,W+h,check 0,jump,17+count,
     instr 18468 (-3) 0 1,h,check 0,jump,19+count,
     instr 18468 0 (-2) 1,h,check 0] ++ more ++
    [next,count,lit,0,copy (-6),ret,
     next,1,lit,1,instr 18468 0 (-6) 1,2*h,ret,
     next,1,lit,2,instr 18468 (-6) 0 1,2*h,ret]

#print axioms oneBit
#print axioms dot
#print axioms test
#print axioms wrapped
end Endpoint
