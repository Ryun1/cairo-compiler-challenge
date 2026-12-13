-- Whole-function decoding for the checked arithmetic-output fragment.
-- See review.py for the shared register/address and fixed-division semantics.
namespace Checked.Outputs
open Translation DivMod

def fp (off : Int) : Ref := ⟨true,off⟩

-- With a runtime nonzero width-limited divisor, the compiler uses a gap
-- witness instead of a shifted remainder. No assumption on hint honesty.
def dynamic (x d q r plus gap prod : Nat) : Prop :=
  r < W ∧ plus = (r+1)%prime ∧ d = (gap+plus)%prime ∧ gap < W ∧
  q < W ∧ prod = (d*q)%prime ∧ x = (prod+r)%prime

def Safe (x d : Nat) : Prop :=
  0 < d ∧ d ≤ W ∧ W*d + W < prime ∧ x < W

theorem dynamic_unique (x d q r plus gap prod : Nat) (safe : Safe x d) :
    dynamic x d q r plus gap prod ↔
      q = x/d ∧ r = x%d ∧ plus = r+1 ∧ gap = d-(r+1) ∧ prod = d*q := by
  obtain ⟨hd,sz,lim,hx⟩ := safe
  have big : 2*W+1 < prime := by decide
  constructor
  · rintro ⟨hr,ha,hg,hb,hq,hm,he⟩
    have bound := Nat.mul_lt_mul_of_pos_right hq hd
    rw [Nat.mul_comm q d] at bound
    rw [Nat.mod_eq_of_lt (by omega)] at ha hg hm he
    have div : x/d = q ∧ x%d = r := (Nat.div_mod_unique hd).mpr (by omega)
    exact ⟨div.1.symm,div.2.symm,ha,by omega,hm⟩
  · rintro ⟨rfl,rfl,rfl,rfl,rfl⟩
    have hr := Nat.mod_lt x hd
    have hq := Nat.div_le_self x d
    have h := Nat.div_add_mod x d
    unfold dynamic
    rw [Nat.mod_eq_of_lt (by omega : x%d+1 < prime),
        Nat.mod_eq_of_lt (by omega : (d-(x%d+1))+(x%d+1) < prime),
        Nat.mod_eq_of_lt (by omega : d*(x/d) < prime),
        h, Nat.mod_eq_of_lt (by omega : x < prime)]
    omega

structure Gap where
  raw : Check
  plus : Insn
  diff : Insn
  gap : Check
  quotient : Check
  multiply : Insn
  reconstruct : Insn
  deriving DecidableEq

def gapParse : List Nat → Option Gap
  | [a,b,c,d,e,f,g,h] => do
    return ⟨← rcDecode a, ← decode [b,c], ← decode [d], ← rcDecode e, ← rcDecode f,
            ← decode [g], ← decode [h]⟩
  | _ => none

def gapTemplate (i : Int) : Gap :=
  ⟨⟨ap 4, fp (-5), i⟩,
   ⟨ap (-1), ap 3, .imm 1, false, true⟩,
   ⟨fp (-3), ap (-1), .cell (ap (-2)), false, true⟩,
   ⟨ap (-2), fp (-5), i+1⟩,
   ⟨ap (-1), fp (-5), i+2⟩,
   ⟨ap (-3), fp (-3), .cell (ap (-2)), true, false⟩,
   ⟨fp (-4), ap (-3), .cell (ap (-1)), false, false⟩⟩

def Gap.holds (s : Gap) (m : Mem) : Prop :=
  s.raw.dst.read m 0 < W ∧ s.plus.holds m 1 ∧ s.diff.holds m 2 ∧
  s.gap.dst.read m 3 < W ∧ s.quotient.dst.read m 4 < W ∧
  s.multiply.holds m 5 ∧ s.reconstruct.holds m 5

theorem gap_normal (i : Int) (m : Mem) :
    (gapTemplate i).holds m ↔
     dynamic (m (fp (-4))) (m (fp (-3))) (m (ap 3)) (m (ap 4))
       (m (ap 0)) (m (ap 1)) (m (ap 2)) := by
  rfl

-- Resolve a bytecode stage against its own AP origin, keeping FP fixed.
inductive Stage where
  | fixed (body : Code)
  | runtime (body : Gap)
  deriving DecidableEq

def stageDecode (dyn : Bool) (words : List Nat) : Option Stage :=
  if dyn then Stage.runtime <$> gapParse words else Stage.fixed <$> DivMod.parse words

def expectedStage (dyn : Bool) (d : Nat) (idx : Int) : Stage :=
  if dyn then .runtime (gapTemplate idx)
  else .fixed (template (fp (-3)) (fp (-4)) idx d)

def Stage.holds : Stage → Mem → Prop
  | .fixed c => c.holds
  | .runtime c => c.holds

def witness (dyn : Bool) (m : Mem) (x d : Nat) : Prop :=
  if dyn then
    m (ap 3) = x/d ∧ m (ap 4) = x%d ∧ m (ap 0) = m (ap 4)+1 ∧
    m (ap 1) = d-(m (ap 4)+1) ∧ m (ap 2) = d * m (ap 3)
  else
    m (ap 0) = x/d ∧ m (ap 1) = x%d ∧ m (ap 2) = m (ap 1)+(W-d) ∧
    m (ap 3) = m (ap 0)*d

def inputs (dyn : Bool) (m : Mem) (x d : Nat) : Prop :=
  if dyn then m (fp (-4)) = x ∧ m (fp (-3)) = d else m (fp (-3)) = x

theorem stage_exact (dyn : Bool) (idx : Int) (x d : Nat) (m : Mem)
    (args : inputs dyn m x d) (safe : Safe x d) :
    (expectedStage dyn d idx).holds m ↔ witness dyn m x d := by
  cases dyn
  · change m (fp (-3)) = x at args
    change (template (fp (-3)) (fp (-4)) idx d).holds m ↔ _
    rw [interpret]
    change constraints (m (fp (-3))) _ _ _ _ _ ↔ _
    rw [args]
    exact unique _ _ _ _ _ _ safe.1 safe.2.1 safe.2.2.1 safe.2.2.2
  · change m (fp (-4)) = x ∧ m (fp (-3)) = d at args
    change (gapTemplate idx).holds m ↔ _
    rw [gap_normal, args.1, args.2]
    exact dynamic_unique _ _ _ _ _ _ _ safe

-- The atom decoders below reject every unaccounted bit as well as extra
-- instructions. The ordinary ret uses FP[-2] and FP[-1] as caller frame.
def fields (word flags : Nat) (a b c : Int) : Bool :=
  decide (word / 2^48 = flags ∧ offset word = a ∧ offset (word / 2^16) = b ∧
    offset (word / 2^32) = c)

def ret (w : Nat) : Bool := fields w (8192+128+8+2+1) (-2) (-1) (-1)

-- Decode [ap] = [ap+off], ap++.
def pushAP (w : Nat) : Option Int := do
  let src := offset (w / 2^32)
  guard (fields w (16384+2048+16+2) 0 (-1) src)
  return src

-- Decode [ap] = [fp+base] + count, ap++. Only pointer arithmetic.
def pushPtr (w count : Nat) (base : Int) : Option Nat := do
  let i ← decode [w,count]
  guard (i = ⟨ap 0,fp base,.imm count,false,true⟩)
  return count

-- The extracted result always starts with a fresh builtin pointer.
-- For a panic-capable signature the subsequent cell is a success tag.
structure Exit where
  cells : Nat
  tag : Option Nat
  first : Int
  second : Int
  deriving DecidableEq

def exitDecode (dyn : Bool) : List Nat → Option Exit
  | [w,n,a,b,c] => do
    guard dyn
    guard (ret c)
    return ⟨← pushPtr w n (-5), none, ← pushAP a, ← pushAP b⟩
  | [w,n,p,t,a,b,c] => do
    guard (!dyn)
    guard (fields p (16384+2048+4+2) 0 (-1) 1)
    guard (t < prime ∧ ret c)
    return ⟨← pushPtr w n (-4), some t, ← pushAP a, ← pushAP b⟩
  | _ => none

structure Program where
  first : Stage
  second : Option Stage
  last : Exit
  deriving DecidableEq

-- Both forms of the division stage occupy eight words. The second
-- invocation in a two-stage program starts at PC 8 and builtin cell 3.
def division (dyn shared : Bool) (ws : List Nat) : Option Program := do
  let first ← stageDecode dyn (ws.take 8)
  if shared then
    return ⟨first,none,← exitDecode dyn (ws.drop 8)⟩
  else
    return ⟨first,some (← stageDecode dyn ((ws.drop 8).take 8)),
           ← exitDecode dyn (ws.drop 16)⟩

def divPattern (dyn shared : Bool) (d : Nat) : Program :=
  ⟨expectedStage dyn d 0,
   if shared then none else some (expectedStage dyn d 3),
   if dyn then ⟨if shared then 3 else 6, none, if shared then -3 else -8, -3⟩
   else ⟨if shared then 3 else 6, some 0, if shared then -6 else -10, -6⟩⟩

def Stage.delta : Stage → Nat
  | .fixed _ => 4
  | .runtime _ => 5

def frame (m : Mem) (k : Nat) : Mem := fun a => a.read m k

def Program.holds (p : Program) (m : Mem) : Prop :=
  p.first.holds m ∧ match p.second with
    | none => True
    | some body => body.holds (frame m p.first.delta)

-- Addresses of q and r are relative to the AP after all stages, the
-- builtin pointer, the optional tag and each preceding output cell.
-- Output stores are fresh, so project them directly to their values.
def Program.result (p : Program) (m : Mem) : Nat × Option Nat × Nat × Nat :=
  let delta := p.first.delta + (p.second.map Stage.delta).getD 0
  let k := delta + 1 + p.last.tag.isSome.toNat
  (p.last.cells, p.last.tag, (ap p.last.first).read m k, (ap p.last.second).read m (k+1))

def resultSpec (dyn shared : Bool) (x d : Nat) : Nat × Option Nat × Nat × Nat :=
  (if shared then 3 else 6, if dyn then none else some 0, x/d, x%d)

def witnesses (dyn shared : Bool) (m : Mem) (x d : Nat) : Prop :=
  witness dyn m x d ∧
    (if shared then True else witness dyn (frame m (if dyn then 5 else 4)) x d)

theorem interpreted (dyn shared : Bool) (m : Mem) (x d : Nat)
    (args : inputs dyn m x d) (safe : Safe x d) :
    (divPattern dyn shared d).holds m ↔ witnesses dyn shared m x d := by
  have other (k : Nat) : inputs dyn (frame m k) x d := by cases dyn <;> exact args
  have len : (expectedStage dyn d 0).delta = if dyn then 5 else 4 := by cases dyn <;> rfl
  cases shared
  · change (expectedStage dyn d 0).holds m ∧
      (expectedStage dyn d 3).holds (frame m (expectedStage dyn d 0).delta) ↔ _
    rw [stage_exact _ _ _ _ _ args safe,len,stage_exact _ _ _ _ _ (other _) safe]
    rfl
  · exact and_congr (stage_exact dyn 0 x d m args safe) Iff.rfl

private theorem both {α : Type} (f : Nat → Nat → α) {a b c d : Nat}
    (h : a = c) (g : b = d) : f a b = f c d := by rw [h,g]

theorem routed (dyn shared : Bool) (m : Mem) (x d : Nat) (ok : witnesses dyn shared m x d) :
    (divPattern dyn shared d).result m = resultSpec dyn shared x d := by
  cases dyn <;> cases shared <;> simp only [witnesses,witness,Bool.false_eq_true,ite_false,ite_true] at ok
  · exact both (fun q r => ((6,(some 0,q,r)) : Nat × Option Nat × Nat × Nat))
      ok.1.1 ok.2.2.1
  · exact both (fun q r => ((3,(some 0,q,r)) : Nat × Option Nat × Nat × Nat))
      ok.1.1 ok.1.2.1
  · exact both (fun q r => ((6,(none,q,r)) : Nat × Option Nat × Nat × Nat))
      ok.1.1 ok.2.2.1
  · exact both (fun q r => ((3,(none,q,r)) : Nat × Option Nat × Nat × Nat))
      ok.1.1 ok.1.2.1

-- Construct the witness directly from the input. Distinct stages use
-- disjoint AP intervals, with no dependence on an honest witness oracle.
def canonical (dyn : Bool) (x d : Nat) : Mem := fun a =>
  if a.fp then
    if dyn && a.off == -3 then d else x
  else if dyn then
    match a.off.toNat % 5 with
    | 0 => x%d+1
    | 1 => d-(x%d+1)
    | 2 => d*(x/d)
    | 3 => x/d
    | _ => x%d
  else
    match a.off.toNat % 4 with
    | 0 => x/d
    | 1 => x%d
    | 2 => x%d+(W-d)
    | _ => x/d*d

theorem canonical_ok (dyn shared : Bool) (x d : Nat) :
    inputs dyn (canonical dyn x d) x d ∧ witnesses dyn shared (canonical dyn x d) x d := by
  cases dyn <;> cases shared <;> simp [canonical,inputs,witnesses,witness,frame,ap,fp,Ref.read]

-- All reachable result values, after hiding internal temporary cells.
def produces (dyn : Bool) (p : Program) (x d : Nat)
    (out : Nat × Option Nat × Nat × Nat) : Prop :=
  ∃ m, inputs dyn m x d ∧ p.holds m ∧ p.result m = out

def Correct (dyn shared : Bool) (ws : List Nat) (x d : Nat) : Prop :=
  ∃ p, division dyn shared ws = some p ∧
    ∀ out, produces dyn p x d out ↔ out = resultSpec dyn shared x d

theorem certified (dyn shared : Bool) (ws : List Nat) (x d : Nat) (safe : Safe x d)
    (dec : division dyn shared ws = some (divPattern dyn shared d)) :
    Correct dyn shared ws x d := by
  refine ⟨_,dec,?_⟩
  intro out
  constructor
  · rintro ⟨m,args,exec,rfl⟩
    exact routed dyn shared m x d ((interpreted dyn shared m x d args safe).mp exec)
  · rintro rfl
    obtain ⟨args,vals⟩ := canonical_ok dyn shared x d
    exact ⟨_,args,(interpreted dyn shared _ x d args safe).mpr vals,routed dyn shared _ x d vals⟩

theorem safe_size (x d : Nat) (hx : x < W) (hd : 0 < d) (size : d ≤ 2^122) : Safe x d := by
  have cap : 2^122 ≤ W := by decide
  have bound : W * 2^122 + W < prime := by decide
  exact ⟨hd, Nat.le_trans size cap, Nat.lt_of_le_of_lt
    (Nat.add_le_add_right (Nat.mul_le_mul_left W size) W) bound, hx⟩

theorem fixed_certificate (shared : Bool) (ws : List Nat) (d : Nat)
    (h : division false shared ws = some (divPattern false shared d))
    (hd : 0 < d ∧ d ≤ 2^122) :
    ∀ x, x < W → Correct false shared ws x d := by
  exact fun x hx => certified _ _ _ _ _ (safe_size x d hx hd.1 hd.2) h

theorem runtime_certificate (shared : Bool) (ws : List Nat)
    (h : division true shared ws = some (divPattern true shared 0)) :
    ∀ x d, x < W → 0 < d → d ≤ 2^122 → Correct true shared ws x d := by
  intro x d hx hd lim
  exact certified _ _ _ _ _ (safe_size x d hx hd lim) h

-- The source signatures narrow the dynamic divisor to at most 64 bits.
-- Fixed divisors use the precise output type of bounded_int_div_rem.
def ValidFixed (shared : Bool) (ws : List Nat) (d : Nat) : Prop :=
  ∀ width x : Nat, width ≤ 128 → 0 < d → d < 2^width → x < 2^width →
    Correct false shared ws x d ∧
    x/d ≤ (2^width-1)/d ∧ x%d ≤ d-1 ∧ x/d < 2^width ∧ x%d < 2^width

def ValidRuntime (shared : Bool) (ws : List Nat) : Prop :=
  ∀ width x d : Nat, width ≤ 64 → 0 < d → d < 2^width → x < 2^width →
    Correct true shared ws x d ∧ x/d < 2^width ∧ x%d < 2^width

theorem typed_fixed (shared : Bool) (ws : List Nat) (d : Nat)
    (h : division false shared ws = some (divPattern false shared d))
    (hd : 0 < d ∧ d ≤ 2^122) : ValidFixed shared ws d := by
  intro width x bound positive size hx
  have hx' : x < W := Nat.lt_of_lt_of_le hx (Nat.pow_le_pow_right (by decide) bound)
  have hr := Nat.mod_lt x positive
  have hq := Nat.div_le_self x d
  exact ⟨fixed_certificate shared ws d h hd x hx',
    Nat.div_le_div_right (by omega),by omega,by omega,by omega⟩

theorem typed_runtime (shared : Bool) (ws : List Nat)
    (h : division true shared ws = some (divPattern true shared 0)) : ValidRuntime shared ws := by
  intro width x d bound positive size hx
  have hx' : x < W := Nat.lt_of_lt_of_le hx (Nat.pow_le_pow_right (by decide) (by omega))
  have hd : d ≤ 2^122 := Nat.le_trans (Nat.le_of_lt size) (Nat.pow_le_pow_right (by decide) (by omega))
  exact ⟨runtime_certificate shared ws h x d hx' positive hd,
    Nat.lt_of_le_of_lt (Nat.div_le_self x d) hx, Nat.lt_trans (Nat.mod_lt x positive) size⟩

-- A bitwise instance writes two inputs at the current pointer and
-- obtains AND, XOR, OR at offsets 2, 3, 4. Decode the order of the
-- sources and the exact offset of each demanded output independently.
def writePair (idx : Int) (a b : Nat) : Option Bool := do
  let flags := 16384+2+1
  if fields a flags (-4) (-5) idx && fields b flags (-3) (-5) (idx+1) then
    return false
  guard (fields a flags (-3) (-5) idx && fields b flags (-4) (-5) (idx+1))
  return true

def pushBuiltin (w : Nat) : Option Nat := do
  let i := offset (w / 2^32)
  guard (fields w (16384+2048+2) 0 (-5) i && decide (i ≥ 0))
  return i.toNat

structure Bits where
  swaps : List Bool
  ptr : Nat
  first : Nat
  second : Nat
  third : Nat
  deriving DecidableEq

def bitwise (ws : List Nat) : Option Bits := do
  let (pairs,tail) ← match ws with
    | [a,b,c,d,e,f,g,h] => do pure ([← writePair 0 a b],[c,d,e,f,g,h])
    | [a,b,c,d,e,f,g,h,i,j,k,l] => do
      pure ([← writePair 0 a b, ← writePair 5 c d, ← writePair 10 e f],[g,h,i,j,k,l])
    | _ => none
  let [p,n,r,s,t,u] := tail | none
  guard (ret u)
  return ⟨pairs, ← pushPtr p n (-5), ← pushBuiltin r, ← pushBuiltin s, ← pushBuiltin t⟩

def bitPattern (shared : Bool) : Bits :=
  if shared then ⟨[false],5,2,3,4⟩ else ⟨[false,true,false],15,2,8,14⟩

def builtin (x y : Nat) : List Nat := [x,y,x &&& y,x ^^^ y,x ||| y]

def Bits.run (program : Bits) (x y : Nat) : Nat × Option Nat × Option Nat × Option Nat :=
  let cells := program.swaps.flatMap (fun swap => if swap then builtin y x else builtin x y)
  (program.ptr,cells[program.first]?,cells[program.second]?,cells[program.third]?)

def ValidBits (shared : Bool) (ws : List Nat) : Prop :=
    ∃ p, bitwise ws = some p ∧
      ∀ width x y : Nat, width ≤ 128 → x < 2^width → y < 2^width →
        x < 2^251 ∧ y < 2^251 ∧ p.ptr = 5*p.swaps.length ∧
        p.run x y = (if shared then 5 else 15, some (x &&& y), some (x ^^^ y), some (x ||| y)) ∧
        x &&& y < 2^width ∧ x ^^^ y < 2^width ∧ x ||| y < 2^width

theorem bit_certificate (shared : Bool) (ws : List Nat) (dec : bitwise ws = some (bitPattern shared)) :
    ValidBits shared ws := by
  refine ⟨_,dec,?_⟩
  intro width x y bound hx hy
  have cap : 2^width ≤ 2^251 := Nat.pow_le_pow_right (by decide) (by omega)
  refine ⟨Nat.lt_of_lt_of_le hx cap,Nat.lt_of_lt_of_le hy cap,?_,?_,Nat.and_lt_two_pow _ hy,
    Nat.xor_lt_two_pow hx hy,Nat.or_lt_two_pow hx hy⟩
  · cases shared <;> rfl
  · cases shared
    · change (15,some (x &&& y),some (y ^^^ x),some (x ||| y)) =
        ((15,some (x &&& y),some (x ^^^ y),some (x ||| y)) : Nat × Option Nat × Option Nat × Option Nat)
      rw [Nat.xor_comm]
    · rfl

#print axioms fixed_certificate
#print axioms runtime_certificate
#print axioms bit_certificate
end Checked.Outputs
