import Std

-- An order certificate for the Cairo prime with only kernel arithmetic.
namespace CairoPrime
local notation "P" => (2^251+17*2^192+1 : Nat)

def root : Nat := 145784604816374866144131285430889962727208297722245411306711449302875041684

def squares (b d : Nat) : Nat → Nat
  | 0 => b%d
  | n+1 => let x := squares b d n; (x*x)%d

theorem powers (b d n : Nat) : squares b d n = b^(2^n)%d := by
  induction n with
  | zero => simp [squares]
  | succ n ih =>
    rw [squares,ih,Nat.pow_succ 2,Nat.pow_mul,Nat.pow_two]
    exact (Nat.mul_mod _ _ _).symm

set_option maxRecDepth 4096 in
set_option maxHeartbeats 2400000 in
theorem certificate : squares root P 191 = P-1 := by
  decide +kernel

theorem neg (b d : Nat) (size : d>2) (h : b%d=d-1) : b^2%d=1 := by
  have eq : (d-1)*(d-1) = 1+d*(d-2) := by
    rw [Nat.sub_mul,Nat.mul_sub d d 1,Nat.mul_sub d d 2]
    simp only [Nat.one_mul,Nat.mul_one,Nat.mul_two]
    have := Nat.mul_le_mul_left d (show 2≤d by omega)
    rw [Nat.mul_two] at this
    omega
  rw [Nat.pow_two,Nat.mul_mod,h,eq,Nat.add_mul_mod_self_left,Nat.mod_eq_of_lt (by omega)]

theorem odd (b d i : Nat) (size : d>2) (h : b%d=d-1) : b^(2*i+1)%d=d-1 := by
  rw [Nat.pow_succ,Nat.pow_mul,Nat.mul_mod,Nat.pow_mod,neg b d size h,Nat.one_pow,
      Nat.mod_eq_of_lt (show 1<d by omega),Nat.one_mul,Nat.mod_mod,h]

theorem parity (d n b i : Nat) (size : d>2) (h : b^(2^n)%d=d-1)
    (bad : b^i%d=1) : i%2=0 := by
  have even : i%2=0 := by
    apply Classical.byContradiction
    intro oddi
    have same : (b^i)^(2^n)%d = 1 := by
      rw [Nat.pow_mod,bad,Nat.one_pow,Nat.mod_eq_of_lt (by omega)]
    rw [←Nat.pow_mul,Nat.mul_comm i,Nat.pow_mul,show i=2*(i/2)+1 by omega,
        odd _ d _ size h] at same
    omega
  exact even

theorem no_short (d n b i : Nat) (size : d>2) (h : b^(2^n)%d=d-1)
    (pos : 0<i) (bound : i<2^(n+1)) : b^i%d≠1 := by
  induction n generalizing b i with
  | zero =>
    intro bad
    have even := parity _ _ _ _ size h bad
    simp at bound; omega
  | succ n ih =>
    intro bad
    have even := parity _ _ _ _ size h bad
    have smaller : (b^2)^(2^n)%d=d-1 := by
      rw [←Nat.pow_mul,Nat.mul_comm 2,←Nat.pow_succ,h]
    have shorter : (b^2)^(i/2)%d=1 := by
      rw [←Nat.pow_mul,show 2*(i/2)=i by omega,bad]
    rw [Nat.pow_succ] at bound
    exact ih (b^2) (i/2) smaller (by omega) (by omega) shorter

theorem separate (d n b i j : Nat) (size : d>2) (h : b^(2^n)%d=d-1)
    (lt : i<j) (bound : j<2^(n+1)) : b^i%d ≠ b^j%d := by
  intro equal
  let m := 2^(n+1)
  have unit : b^m%d=1 := by
    unfold m
    rw [Nat.pow_succ,Nat.pow_mul,neg _ _ size h]
  have hm : j<m := bound
  have back : b^(m+(j-i))%d=1 := by
    rw [show m+(j-i)=j+(m-i) by omega,Nat.pow_add,Nat.mul_mod,←equal,
        ←Nat.mul_mod,←Nat.pow_add,show i+(m-i)=m by omega,unit]
  rw [Nat.pow_add,Nat.mul_mod,unit,Nat.one_mul,Nat.mod_mod] at back
  exact no_short d n b (j-i) size h (by omega) (by omega) back

theorem distinct (f : Nat → Nat) (m : Nat)
    (inj : ∀ i j, i<j → j<m → f i ≠ f j)
    (l : List Nat) (valid : ∀ a∈l, a<m) (unique : l.Nodup) :
    (l.map f).Nodup := by
  induction l with
  | nil => simp
  | cons a l ih =>
    rw [List.nodup_cons] at unique
    rw [List.map_cons,List.nodup_cons]
    refine ⟨?_,ih (fun x hx => valid x (List.mem_cons_of_mem _ hx)) unique.2⟩
    intro bad
    obtain ⟨b,hb,e⟩ := List.mem_map.mp bad
    have ha := valid a (by simp)
    have hb' := valid b (List.mem_cons_of_mem _ hb)
    have ne : a ≠ b := by intro ab; subst b; exact unique.1 hb
    by_cases lt : b<a
    · exact inj b a lt ha e
    · exact inj a b (by omega) hb' e.symm

theorem order (d n b p : Nat) (size : d>2) (dv : d∣p) (big : p>0)
    (cert : squares b p n=p-1) : 2^(n+1)≤d := by
  rw [powers] at cert
  have root_neg : b^(2^n)%d=d-1 := by
    rw [←Nat.mod_mod_of_dvd _ dv,cert]
    have zero := Nat.mod_eq_zero_of_dvd dv
    have pos : d>0 := by omega
    have small := Nat.mod_lt (p-1) pos
    have e : ((p-1)%d+1)%d=0 := by
      rw [Nat.mod_add_mod,show p-1+1=p by omega,zero]
    by_cases h : (p-1)%d+1<d
    · rw [Nat.mod_eq_of_lt h] at e; omega
    · omega
  let f := fun i => b^i%d
  have distinct_values := distinct f (2^(n+1))
    (fun i j => separate d n b i j size root_neg) (List.range (2^(n+1))) (by simp) List.nodup_range
  have subset : (List.range (2^(n+1))).map f ⊆ List.range d := by
    intro x hx
    obtain ⟨i,_,rfl⟩ := List.mem_map.mp hx
    exact List.mem_range.mpr (Nat.mod_lt _ (by omega))
  simpa using distinct_values.length_le_of_subset subset

theorem factor (d : Nat) (hd : d∣P) (large : 1<d) : 2^192≤d := by
  have ne : d≠2 := by intro h; subst d; exact (by decide +kernel : ¬2∣P) hd
  exact order d 191 root P (by omega) hd (by decide) certificate

theorem prime (d : Nat) (hd : d∣P) : d=1 ∨ d=P := by
  obtain ⟨q,hq⟩ := hd
  by_cases td : d≤1
  · have : 0<d := by
      apply Nat.pos_of_ne_zero
      intro e; rw [e,Nat.zero_mul] at hq; omega
    omega
  by_cases tq : q≤1
  · have : 0<q := by
      apply Nat.pos_of_ne_zero
      intro e; rw [e,Nat.mul_zero] at hq; omega
    rw [show q=1 by omega,Nat.mul_one] at hq
    exact Or.inr hq.symm
  have bad := Nat.mul_le_mul (factor d ⟨q,hq⟩ (by omega))
    (factor q ⟨d, hq.trans (Nat.mul_comm _ _)⟩ (by omega))
  omega

theorem bit (x : Nat) (small : x<P) (constraint : x*x%P=x) : x=0 ∨ x=1 := by
  by_cases zero : x=0
  · exact Or.inl zero
  have gcd := prime (Nat.gcd P x) (Nat.gcd_dvd_left _ _)
  have dvd : P ∣ x*(x-1) := by
    rw [Nat.mul_sub,Nat.mul_one]
    exact ⟨x*x/P,by have h:=Nat.mod_add_div (x*x) P; omega⟩
  rcases gcd with coprime|same
  · have h := (Nat.coprime_iff_gcd_eq_one.mpr coprime).dvd_of_dvd_mul_left dvd
    have e := Nat.mod_eq_zero_of_dvd h
    rw [Nat.mod_eq_of_lt (by omega)] at e
    omega
  · have h := Nat.gcd_dvd_right P x
    rw [same] at h
    exact Or.inl ((Nat.mod_eq_of_lt small).symm.trans (Nat.mod_eq_zero_of_dvd h))

#print axioms certificate
#print axioms prime
#print axioms bit
end CairoPrime
