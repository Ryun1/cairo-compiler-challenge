namespace Checked.Guarantee

-- Straight-line CASM with write-once cells. Use absolute cell numbers in
-- the equations. Rendering computes all relative references using ap.
-- The inputs are [rc,x,y]. Cell 0 is high and cell 1 is low. The return
-- suffix exposes [rc+9,cell 1,cell 0]. A fresh range-check segment gives
-- one independent 128-bit bound per consecutive offset. Hints can choose
-- arbitrary witnesses, so they are absent from the instruction stream.
inductive Cell where
  | ap (n : Fin 17)
  | x | y
  | imm (n : Nat)

def Cell.render (ap : Nat) : Cell → String
  | .ap n => "[ap + " ++ toString ((n.val : Int) - ap) ++ "]"
  | .x => "[fp + -4]"
  | .y => "[fp + -3]"
  | .imm n => toString n

def Cell.read (x y : Nat) (m : Vector Nat 17) : Cell → Nat
  | .ap n => m[n]
  | .x => x
  | .y => y
  | .imm n => n

inductive Rule where
  | rc (v : Cell)
  | add (dst a b : Cell)
  | mul (dst a b : Cell)

def Rule.holds (x y : Nat) (m : Vector Nat 17) : Rule → Prop
  | .rc v => v.read x y m < 2^128
  | .add d a b => d.read x y m = (a.read x y m + b.read x y m) % prime
  | .mul d a b => d.read x y m = (a.read x y m * b.read x y m) % prime

def Rule.render (ap rc : Nat) : Rule → String
  | .rc v => v.render ap ++ " = [[fp + -5] + " ++ toString rc ++ "]"
  | .add d a b => d.render ap ++ " = " ++ a.render ap ++ " + " ++ b.render ap
  | .mul d a b => d.render ap ++ " = " ++ a.render ap ++ " * " ++ b.render ap

def Rule.width : Rule → Nat
  | .add _ _ (.imm _) | .mul _ _ (.imm _) => 2
  | _ => 1

abbrev Body := List (Rule × Bool)

def render : Body → Nat → Nat → Nat → List String
  | [], ap, pc, rc =>
    ["[ap + 0] = [fp + -5] + " ++ toString rc ++ ", ap++; // " ++ toString pc,
     "[ap + 0] = " ++ Cell.render (ap+1) (.ap 1) ++ ", ap++; // " ++ toString (pc+2),
     "[ap + 0] = " ++ Cell.render (ap+2) (.ap 0) ++ ", ap++; // " ++ toString (pc+3),
     "ret; // " ++ toString (pc+4)]
  | (op,inc)::tail, ap, pc, rc =>
    let next := match op with | .rc _ => rc+1 | _ => rc
    (op.render ap rc ++ (if inc then ", ap++" else "") ++ "; // " ++ toString pc) ::
      render tail (ap+inc.toNat) (pc+op.width) next

def body : Body := [
  (.add (.ap 4) (.ap 2) (.imm (2^128-2^64)),true),
  (.rc (.ap 4),true), (.rc (.ap 2),true), (.rc (.ap 3),false),
  (.mul (.ap 5) (.ap 3) (.imm (2^64)),true),
  (.add .x (.ap 5) (.ap 2),false),
  (.mul (.ap 6) (.ap 2) .y,true), (.mul (.ap 7) (.ap 3) .y,true),
  (.add (.ap 10) (.ap 9) (.imm (2^128-2^64)),true),
  (.rc (.ap 10),true), (.rc (.ap 9),true), (.rc (.ap 8),false),
  (.mul (.ap 11) (.ap 8) (.imm (2^64)),true),
  (.add (.ap 7) (.ap 11) (.ap 9),false),
  (.mul (.ap 12) (.ap 9) (.imm (2^64)),true),
  (.add (.ap 16) (.ap 6) (.ap 12),true),
  (.add (.ap 14) (.ap 13) (.imm (2^128-2^65)),true),
  (.rc (.ap 14),true), (.rc (.ap 13),true), (.rc (.ap 1),false),
  (.mul (.ap 15) (.ap 13) (.imm (2^128)),false),
  (.add (.ap 16) (.ap 15) (.ap 1),false),
  (.add (.ap 0) (.ap 8) (.ap 13),false)]

def listing := "ap += 2; // 0" :: render body 2 2 0

def holds (x y : Nat) (m : Vector Nat 17) (ops : Body) : Prop :=
  ops.foldr (fun row rest => row.1.holds x y m ∧ rest) True

def original (x y hi lo : Nat) : Prop :=
  ∃ r q f s a b u d g t e c h z p : Nat,
    holds x y #v[hi,lo,r,q,f,s,a,b,u,d,g,t,e,c,h,z,p] body

-- Flatten the equations once before quantifying the temporary cells.
set_option maxRecDepth 8192 in
theorem flatten (x y hi lo r q f s a b u d g t e c h z p : Nat) :
    holds x y #v[hi,lo,r,q,f,s,a,b,u,d,g,t,e,c,h,z,p] body ↔
    f = (r+(2^128-2^64))%prime ∧ f < 2^128 ∧ r < 2^128 ∧ q < 2^128 ∧
    s = (q*2^64)%prime ∧ x = (s+r)%prime ∧ a = (r*y)%prime ∧ b = (q*y)%prime ∧
    g = (d+(2^128-2^64))%prime ∧ g < 2^128 ∧ d < 2^128 ∧ u < 2^128 ∧
    t = (u*2^64)%prime ∧ b = (t+d)%prime ∧ e = (d*2^64)%prime ∧ p = (a+e)%prime ∧
    h = (c+(2^128-2^65))%prime ∧ h < 2^128 ∧ c < 2^128 ∧ lo < 2^128 ∧
    z = (c*2^128)%prime ∧ p = (z+lo)%prime ∧ hi = (u+c)%prime ∧ True := by
  rfl

set_option maxRecDepth 4096 in
theorem original_iff (x y hi lo : Nat) :
    original x y hi lo ↔ accepts x y hi lo := by
  constructor
  · rintro ⟨r,q,f,s,a,b,u,d,g,t,e,c,h,z,p,H⟩
    rw [flatten] at H
    obtain ⟨ef,hf,hr,hq,es,hx,ea,eb,eg,hg,hd,hu,et,hm,ee,ep,eh,
            hh,hc,hl,ez,he,hi',_⟩ := H
    rw [ef] at hf
    rw [es] at hx
    rw [eg] at hg
    rw [eb,et] at hm
    rw [eh] at hh
    rw [ep,ea,ee,ez] at he
    exact ⟨q,r,u,d,c,⟨⟨hr,hf⟩,hq,hx⟩,⟨⟨hd,hg⟩,hu,hm⟩,⟨hc,hh⟩,hl,he,hi'⟩
  · rintro ⟨q,r,u,d,c,⟨⟨hr,hf⟩,hq,hx⟩,⟨⟨hd,hg⟩,hu,hm⟩,⟨hc,hh⟩,hl,he,hi'⟩
    refine ⟨r,q,(r+(2^128-2^64))%prime,(q*2^64)%prime,(r*y)%prime,(q*y)%prime,
      u,d,(d+(2^128-2^64))%prime,(u*2^64)%prime,(d*2^64)%prime,c,
      (c+(2^128-2^65))%prime,(c*2^128)%prime,((r*y)%prime+(d*2^64)%prime)%prime,?_⟩
    rw [flatten]
    exact ⟨rfl,hf,hr,hq,rfl,hx,rfl,rfl,rfl,hg,hd,hu,rfl,hm,rfl,rfl,rfl,
            hh,hc,hl,rfl,he,hi',trivial⟩

#print axioms original_iff
end Checked.Guarantee
