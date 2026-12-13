/- Integer, address and field conversion semantics. Independent of control-flow
   discovery. All upper endpoints are exclusive. A successful field conversion
   returns a typed witness with the requested representative. -/
namespace Casts

abbrev P : Int := 2^251 + 17*2^192 + 1
abbrev H : Int := 2^128

def Canonical (x : Int) := -(2^127) ≤ x ∧ x < 2^251
def Embed (x : Int) := x % P
def RC (x : Int) := Embed x < H

structure Interval where
  lo : Int
  hi : Int
  low : -(2^127) ≤ lo
  high : hi ≤ 2^251

def In (a : Interval) (x : Int) := a.lo ≤ x ∧ x < a.hi
def Fits (a : Interval) (raw : Int) := ∃ x, In a x ∧ raw = Embed x

theorem canonical {a : Interval} {x : Int} (h : In a x) : Canonical x := by
  have := a.low
  have := a.high
  unfold In at h
  unfold Canonical
  omega

theorem injective {x y : Int} (hx : Canonical x) (hy : Canonical y)
    (e : Embed x = Embed y) : x = y := by
  unfold Canonical at *
  unfold Embed P at e
  omega

theorem returns_unique {a : Interval} {x y : Int} (hx : Canonical x)
    (hy : In a y) (e : Embed x = Embed y) : y = x :=
  (injective hx (canonical hy) e).symm

theorem check {a b : Interval} {x raw : Int} (hx : In a x)
    (src : raw = Embed x) : Fits b raw ↔ In b x := by
  constructor
  · rintro ⟨y, hy, e⟩
    have h := returns_unique (canonical hx) hy (src.symm.trans e)
    exact h ▸ hy
  · exact fun h => ⟨x, h, src⟩

theorem widen {a b : Interval} {x raw : Int} (hx : In a x)
    (src : raw = Embed x) (low : b.lo ≤ a.lo) (high : a.hi ≤ b.hi) :
    Fits b raw ∧ In b x := by
  have h : In b x := by unfold In at *; omega
  exact ⟨⟨x, h, src⟩, h⟩

theorem reject {a b : Interval} {raw : Int} (ha : ¬ Fits a raw)
    (low : a.lo ≤ b.lo) (high : b.hi ≤ a.hi) : ¬ Fits b raw := by
  rintro ⟨x, hx, e⟩
  apply ha
  exact (widen hx e low high).1

/- Verify the two primitive RC checks used by Sierra integer downcast. -/
theorem rc_ge {x bound : Int} (h : -H ≤ x - bound ∧ x - bound < H) :
    RC (x - bound) ↔ bound ≤ x := by
  unfold RC Embed P
  unfold H at *
  omega

theorem rc_lt {x bound : Int} (h : -H ≤ x - bound ∧ x - bound < H) :
    RC (x + (H - bound)) ↔ x < bound := by
  unfold RC Embed P
  unfold H at *
  omega

/- Clipping the desired interval to the source range keeps each difference
   within [-2^128, 2^128). Success and failure must each provide their own
   proof, independent of the untrusted branch hint. -/
theorem bound_span {a : Interval} {x c : Int} (hx : In a x)
    (width : a.hi - a.lo ≤ H) (hc : a.lo ≤ c ∧ c ≤ a.hi) :
    -H ≤ x - c ∧ x - c < H := by
  unfold In at hx
  omega

theorem successful {a b : Interval} {x raw : Int} (hx : In a x)
    (src : raw = Embed x) (width : a.hi - a.lo ≤ H)
    (overlap : a.lo < b.hi ∧ b.lo < a.hi) :
    Fits b raw ↔ ((b.lo ≤ a.lo ∨ RC (x - max a.lo b.lo)) ∧
                 (a.hi ≤ b.hi ∨ RC (x + (H - min a.hi b.hi)))) := by
  have h₁ : a.lo ≤ max a.lo b.lo ∧ max a.lo b.lo ≤ a.hi := by
    unfold In at hx
    omega
  have h₂ : a.lo ≤ min a.hi b.hi ∧ min a.hi b.hi ≤ a.hi := by
    unfold In at hx
    omega
  rw [check hx src, rc_ge (bound_span hx width h₁),
      rc_lt (bound_span hx width h₂)]
  unfold In at *
  omega

theorem overflow {a b : Interval} {x raw : Int} (hx : In a x)
    (src : raw = Embed x) (width : a.hi - a.lo ≤ H)
    (overlap : a.lo < b.hi ∧ b.lo < a.hi) :
    ¬ Fits b raw ↔ ((a.lo < b.lo ∧ RC (x + (H - max a.lo b.lo))) ∨
                    (b.hi < a.hi ∧ RC (x - min a.hi b.hi))) := by
  have h₁ : a.lo ≤ max a.lo b.lo ∧ max a.lo b.lo ≤ a.hi := by
    unfold In at hx
    omega
  have h₂ : a.lo ≤ min a.hi b.hi ∧ min a.hi b.hi ≤ a.hi := by
    unfold In at hx
    omega
  rw [check hx src, rc_lt (bound_span hx width h₁),
      rc_ge (bound_span hx width h₂)]
  unfold In at *
  omega

/- The honest witness generator reaches the feasible arm. The inequalities
   used by the two-sided hints are intentionally different from the RC checks.
   The proofs above establish soundness even without relying on these hints. -/
theorem honest_above {x bound : Int} (h : -H ≤ x - bound ∧ x - bound < H) :
    H ≤ Embed (x - bound) ↔ x < bound := by
  have e := rc_ge h
  unfold RC at e
  omega

theorem honest_both {a b : Interval} {x : Int} (hx : In a x)
    (width : a.hi - a.lo ≤ H) (inside : a.lo < b.lo ∧ b.hi < a.hi)
    (nonempty : b.lo < b.hi) :
    Embed (x - b.lo) < b.hi - b.lo ↔ In b x := by
  unfold In at *
  unfold Embed P
  unfold H at *
  omega

theorem honest_overflow {a b : Interval} {x : Int} (hx : In a x)
    (width : a.hi - a.lo ≤ H) (inside : a.lo < b.lo ∧ b.hi < a.hi)
    (nonempty : b.lo < b.hi) (outside : ¬ In b x) :
    Embed (x - b.lo) < H ↔ b.hi ≤ x := by
  have h : a.lo ≤ b.lo ∧ b.lo ≤ a.hi := by omega
  have e := rc_ge (bound_span hx width h)
  unfold RC at e
  unfold In at *
  omega

#print axioms honest_above
#print axioms honest_both
#print axioms honest_overflow
#print axioms canonical
#print axioms injective
#print axioms returns_unique
#print axioms check
#print axioms widen
#print axioms reject
#print axioms rc_ge
#print axioms rc_lt
#print axioms bound_span
#print axioms successful
#print axioms overflow
end Casts
