import Std

namespace Materialize
-- Specialization can either pass the complete typed value in its
-- original position or reconstruct it from a constant. Preserve
-- ordering and arity when switching only a subset of the arguments.
variable {A : Type}

structure Arg (A : Type) where
  value : A
  specialized : Bool
  -- Count only appends needed for reconstructing arrays with more
  -- than four elements anywhere inside this argument.
  largeAppends : Nat

def mask (arg : Arg A) : Arg A :=
  { arg with specialized := arg.specialized && arg.largeAppends == 0 }

def project : List (Arg A) → List A
  | [] => []
  | a::as => if a.specialized then project as else a.value::project as

def recover : List (Arg A) → List A → Option (List A)
  | [], [] => some []
  | [], _::_ => none
  | a::as, xs => do
    if a.specialized then
      return a.value::(← recover as xs)
    else
      let x::rest := xs | none
      return x::(← recover as rest)

theorem restore (args : List (Arg A)) (extra : List A) :
    recover args (project args ++ extra) =
      if extra.isEmpty then some (args.map Arg.value) else none := by
  induction args with
  | nil => cases extra <;> rfl
  | cons a rest ih =>
    cases h : a.specialized <;> simp [recover, project, h, ih] <;>
      cases extra <;> rfl

theorem agree (args : List (Arg A)) :
    recover args (project args) = recover (args.map mask) (project (args.map mask)) := by
  have plain (as : List (Arg A)) :
      recover as (project as) = some (as.map Arg.value) := by
    simpa using restore as []
  rw [plain, plain, List.map_map]
  rfl

-- The continuation observes the same reconstructed values, including
-- any returned state, table lookup error, or decision to continue.
theorem edge {B : Type} (args : List (Arg A)) (body : List A → B) :
    (recover args (project args)).map body =
    (recover (args.map mask) (project (args.map mask))).map body := by
  rw [agree]

def work : List (Arg A) → Nat
  | [] => 0
  | a::as => (if a.specialized then a.largeAppends else 0) + work as

theorem no_rebuild (args : List (Arg A)) : work (args.map mask) = 0 := by
  induction args with
  | nil => rfl
  | cons a as ih =>
    cases h : a.specialized <;> by_cases ha : a.largeAppends = 0 <;>
      simp [mask,work,h,ha,ih]

theorem repeated (args : List (Arg A)) (uses : Nat) :
    uses * work (args.map mask) ≤ uses * work args := by
  rw [no_rebuild, Nat.mul_zero]
  exact Nat.zero_le _

#print axioms restore
#print axioms agree
#print axioms edge
#print axioms no_rebuild
#print axioms repeated
end Materialize
