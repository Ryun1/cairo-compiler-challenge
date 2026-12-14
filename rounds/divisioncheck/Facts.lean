-- Dynamic bounded integer division. The general specialization admits
-- divisor 2^128 (upper exclusive endpoint 2^128+1). Keep it in scope.
namespace Dynamic
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)

inductive Plan where
  | small
  | quotient (cap : Nat)
  | split (cap : Nat)
  deriving DecidableEq

def Plan.cap : Plan → Nat
  | .small => 0
  | .quotient c | .split c => c

def Plan.bound (p : Plan) (d : Nat) : Prop :=
  (if p = .small then d else p.cap)*R < P

def Plan.cover (p : Plan) (x d : Nat) : Prop :=
  match p with
  | .small => True
  | .quotient c => x/d < c
  | .split c => x < c*c

-- A split tests only zero vs nonzero. If q and d both fit either choice
-- works, and every nonzero field element is equivalent to 1.
def choose (p : Plan) (q d f : Nat) : Nat :=
  match p with
  | .small => 0
  | .quotient _ => q
  | .split _ => if f=0 then d else q

def allowed (p : Plan) (q d f : Nat) : Prop :=
  p = .small ∨ choose p q d f < p.cap

def mark (p : Plan) (q d f : Nat) : Nat :=
  if p = .small then 0 else choose p q d f + (R-p.cap)

def hint (p : Plan) (q : Nat) : Nat :=
  match p with
  | .split c => if q < c then 1 else 0
  | _ => 0

structure Cells where
  q : Nat
  r : Nat
  inc : Nat
  gap : Nat
  prod : Nat
  limit : Nat

-- The three basic checks are q, r, gap. For the two wider plans,
-- limit is a fourth check. For small divisors limit is a virtual 0.
def raw (p : Plan) (x d f : Nat) (s : Cells) : Prop :=
  s.r < R ∧ s.inc = (s.r + 1)%P ∧ d = (s.gap + s.inc)%P ∧ s.gap < R ∧
  s.q < R ∧ s.limit = mark p s.q d f % P ∧ s.limit < R ∧
  s.prod = (d*s.q)%P ∧ x = (s.prod+s.r)%P

def expected (p : Plan) (x d f : Nat) : Cells :=
  ⟨x/d,x%d,x%d+1,d-(x%d+1),d*(x/d),mark p (x/d) d f⟩

theorem mark_exact {p : Plan} {q d f k : Nat} (small : p.bound d)
    (hd : d ≤ R) (hq : q<R) :
    (k = mark p q d f % P ∧ k<R) ↔ k = mark p q d f ∧ allowed p q d f := by
  cases p <;> simp [Plan.bound,mark,allowed,Plan.cap,choose] at *
  · exact fun h => by omega
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · split <;> rw [Nat.mod_eq_of_lt (by omega)] <;> omega

theorem no_alias {p : Plan} {q d r f : Nat} (small : p.bound d) (hd : d ≤ R)
    (hq : q < R) (hr : r < d) (ok : allowed p q d f) : d*q+r < P := by
  have h : d*q+r < d*(q+1) := by rw [Nat.mul_add,Nat.mul_one]; omega
  have right : d*R < P → d*q+r < P := fun bound =>
    Nat.lt_trans (Nat.lt_of_lt_of_le h (Nat.mul_le_mul_left d (by omega))) bound
  have left : (q+1)*R < P → d*q+r < P := by
    intro bound
    rw [Nat.mul_comm d (q+1)] at h
    exact Nat.lt_trans (Nat.lt_of_lt_of_le h (Nat.mul_le_mul_left _ hd)) bound
  cases p <;> simp [Plan.bound,allowed,choose,Plan.cap] at small ok
  · exact right small
  · exact left (Nat.lt_of_le_of_lt (Nat.mul_le_mul_right R ok) small)
  · split at ok
    · exact right (Nat.lt_of_le_of_lt (Nat.mul_le_mul_right R (Nat.le_of_lt ok)) small)
    · exact left (Nat.lt_of_le_of_lt (Nat.mul_le_mul_right R ok) small)

theorem all (p : Plan) (x d f : Nat) (s : Cells)
    (pos : 0 < d) (hd : d ≤ R) (small : p.bound d) :
    raw p x d f s ↔
    s = expected p x d f ∧ x/d < R ∧ allowed p (x/d) d f := by
  rcases s with ⟨q,r,n,g,m,k⟩
  simp only [raw,expected,Cells.mk.injEq]
  constructor
  · rintro ⟨hr,rfl,eq,hg,hq,hk,lt,rfl,xr⟩
    obtain ⟨rfl,ok⟩ := (mark_exact small hd hq).mp (And.intro hk lt)
    rw [Nat.mod_eq_of_lt (show r+1<P by omega),Nat.mod_eq_of_lt (by omega)] at eq
    have nw := no_alias small hd hq (show r<d by omega) ok
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt nw] at xr
    have divmod : x/d=q ∧ x%d=r := (Nat.div_mod_unique pos).mpr (by omega)
    rw [divmod.1,divmod.2,Nat.mod_eq_of_lt (by omega : r+1<P),
        Nat.mod_eq_of_lt (by omega : d*q<P)]
    exact ⟨⟨rfl,rfl,rfl,by omega,rfl,rfl⟩,hq,ok⟩
  · rintro ⟨⟨rfl,rfl,rfl,rfl,rfl,rfl⟩,hq,ok⟩
    have hr := Nat.mod_lt x pos
    have nw := no_alias small hd hq hr ok
    obtain ⟨he,hl⟩ := (mark_exact (f:=f) small hd hq).mpr (And.intro rfl ok)
    refine ⟨by omega, (Nat.mod_eq_of_lt (by omega)).symm, ?_, by omega, hq, he, hl,
            (Nat.mod_eq_of_lt (by omega)).symm, ?_⟩
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt nw,Nat.div_add_mod]

theorem honest (p : Plan) (x d : Nat) (pos : 0 < d) (cover : p.cover x d) :
    allowed p (x/d) d (hint p (x/d)) := by
  cases p with
  | small => exact Or.inl rfl
  | quotient _ => exact Or.inr cover
  | split c =>
    simp only [Plan.cover] at cover
    by_cases fit : x/d<c
    · simp [allowed,choose,hint,Plan.cap,fit]
    · have other : d<c := by
        apply Nat.lt_of_not_ge
        intro large
        exact fit ((Nat.div_lt_iff_lt_mul pos).mpr
          (Nat.lt_of_lt_of_le cover (Nat.mul_le_mul_left c (by omega))))
      simp [allowed,choose,hint,Plan.cap,fit,other]

#print axioms all
#print axioms honest
end Dynamic
