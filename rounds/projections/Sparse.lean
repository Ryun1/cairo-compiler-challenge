/- Connect every projected CASM return cell and range check with
   an arbitrary element count. A zero-index unit pop branches directly
   on length. Other positions instead request range-check witnesses. -/
namespace Sparse
open Replay Window Bridge Projection

def selected (fields : List Nat) (size : Nat) : List Cell :=
  fields.flatMap fun (i : Nat) =>
    (List.range size).map fun (j : Nat) => Cell.elem (i*size+j)

def result (fields : List Nat) (size : Nat) (hit : Bool) : List Cell :=
  if hit then .val 0 0 :: selected fields size
  else .val 0 1 :: List.replicate (fields.length*size) (.val 0 0)

def direct (checked : List Nat) (failure : Option Nat) : Option Bool :=
  if 0 ∈ checked then some true else if failure == some 0 then some false else none

def checks (checked : List Nat) (failure : Option Nat) (size : Nat) : List Cell :=
  (checked.filter (· != 0)).map (fun (i : Nat) => Cell.val 1 (-(i*(size : Int))-1)) ++
    match failure with
    | some (i+1) => [.val (-1) ((i+1)*(size : Int))]
    | _ => []

def sourceResult (fields : List Nat) (size k : Nat) : Result :=
  ⟨direct (fields.take k) fields[k]?, checks (fields.take k) fields[k]? size,
    result fields size (k == fields.length)⟩

def targetResult (fields : List Nat) (size : Nat) (hit : Bool) : Result :=
  let width : Int := needed fields * size
  let rc := if hit then Cell.val 1 (-width) else Cell.val (-1) (width-1)
  ⟨none,[rc],result fields size hit⟩

def verify (code : List Nat) (fields : List Nat) (size k : Nat) (grouped : Bool) : Bool :=
  let hit := k == fields.length
  let branches := if grouped then [hit]
    else List.replicate k true ++ if hit then [] else [false]
  let expected := if grouped then targetResult fields size hit else sourceResult fields size k
  run code 140 {width := fields.length*size, capacity := needed fields*size, branches}
    == some expected

theorem targetHit (count size : Nat) (fields : List Nat)
    (s : 0 < size) (a : 0 < needed fields)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (targetResult fields size true) ↔ needed fields ≤ count := by
  have h := grouped count (needed fields) size s a small fit
  simpa [feasible, targetResult, outcome] using h

theorem targetMiss (count size : Nat) (fields : List Nat)
    (s : 0 < size) (a : 0 < needed fields)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (targetResult fields size false) ↔ count < needed fields := by
  have h := groupedMiss count (needed fields) size s a small fit
  simpa [feasible, targetResult, outcome, Ne.symm (Nat.ne_of_gt a)] using h

theorem before (count size n : Nat) (checked : List Nat)
    (s : 0 < size) (a : ∀ i ∈ checked, i < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    (∀ x ∈ checks checked none size, checkCell (count*size) x) ↔
      ∀ i ∈ checked, i ≠ 0 → i < count := by
  constructor
  · intro h i seen nz
    apply (point count i n size s (a i seen) small fit).mp
    apply h
    simp [checks]
    exact ⟨i,⟨seen,nz⟩,rfl⟩
  · intro h x seen
    simp [checks] at seen
    obtain ⟨i,⟨member,nz⟩,rfl⟩ := seen
    exact (point count i n size s (a i member) small fit).mpr (h i member nz)

theorem passed (count size n : Nat) (checked : List Nat)
    (s : 0 < size) (a : ∀ i ∈ checked, i < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) ⟨direct checked none,checks checked none size,[]⟩ ↔
    (∀ i ∈ checked, i < count) := by
  have h := before count size n checked s a small fit
  by_cases z : 0 ∈ checked
  · simp [feasible, direct, z, first count size s fit,h]
    constructor
    · intro ⟨pos,all⟩ i seen
      by_cases eq : i = 0
      · omega
      · exact all i seen eq
    · intro all
      exact ⟨all 0 z,fun i seen _ => all i seen⟩
  · simp [feasible,direct,z,h]
    constructor
    · intro all i seen
      have ne : i ≠ 0 := by intro eq; rw [eq] at seen; exact z seen
      exact all i seen ne
    · exact fun all i seen _ => all i seen

theorem oldValid (count size n : Nat) (checked : List Nat) (j : Nat)
    (s : 0 < size) (a : ∀ i ∈ checked, i < n)
    (lt : j < n) (missing : j ∉ checked)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) ⟨direct checked (some j),checks checked (some j) size,[]⟩ ↔
    (∀ i ∈ checked, i < count) ∧ count ≤ j := by
  have h := passed count size n checked s a small fit
  cases j with
  | zero =>
    have eq : checks checked (some 0) size = checks checked none size := rfl
    simp [feasible,direct,missing,first count size s fit,eq] at h ⊢
    rw [h,and_comm]
  | succ j =>
    have fail := pointMiss count (j+1) n size s lt small fit
    have eq : checks checked (some (j+1)) size =
        checks checked none size ++ [.val (-1) ((j+1)*(size : Int))] := by simp [checks]
    have same : direct checked (some (j+1)) = direct checked none := by simp [direct]
    rw [same, eq,←h,←fail]
    simp [feasible,or_imp,forall_and,and_assoc]

theorem allHit (count size : Nat) (fields : List Nat)
    (s : 0 < size) (a : 0 < needed fields)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    (feasible (count*size) (sourceResult fields size fields.length) ↔
       feasible (count*size) (targetResult fields size true)) ∧
    (sourceResult fields size fields.length).value = (targetResult fields size true).value := by
  have covered := (covers fields (needed fields)).mp (by omega)
  constructor
  · rw [targetHit count size fields s a small fit, covers]
    simpa [sourceResult,feasible] using passed count size (needed fields) fields s covered small fit
  · simp [sourceResult,targetResult]

theorem firstFail (count size : Nat) (fields : List Nat) (k : Nat)
    (s : 0 < size) (a : k < fields.length)
    (distinct : fields[k] ∉ fields.take k)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (sourceResult fields size k) ↔
      (∀ i ∈ fields.take k, i < count) ∧ count ≤ fields[k] := by
  have covered := (covers fields (needed fields)).mp (by omega)
  have sub : ∀ i ∈ fields.take k, i < needed fields := by
    intro i seen
    exact covered i (List.mem_of_mem_take seen)
  have lt := covered fields[k] (List.getElem_mem a)
  simpa [sourceResult,feasible,a] using
    oldValid count size (needed fields) (fields.take k) fields[k] s sub lt distinct small fit

theorem missing (fields : List Nat) (count : Nat) (h : count < needed fields) :
    ∃ k, ∃ hk : k < fields.length,
      (∀ i ∈ fields.take k, i < count) ∧ count ≤ fields[k] := by
  induction fields with
  | nil => simp [needed] at h
  | cons i rest ih =>
    by_cases miss : count ≤ i
    · exact ⟨0,by simp, by simp, miss⟩
    rw [needed] at h
    obtain ⟨k,hk,pre,bad⟩ := ih (by omega)
    refine ⟨k+1,by simpa using hk,?_,bad⟩
    simp only [List.take_succ_cons, List.forall_mem_cons]
    exact ⟨by omega,pre⟩

theorem allMiss (count size : Nat) (fields : List Nat)
    (s : 0 < size) (a : 0 < needed fields)
    (distinct : ∀ k, ∀ h : k < fields.length, fields[k] ∉ fields.take k)
    (small : (needed fields : Int)*size < R) (fit : (count : Int)*size < R) :
    (∃ k, k < fields.length ∧ feasible (count*size) (sourceResult fields size k) ∧
      (sourceResult fields size k).value = (targetResult fields size false).value) ↔
        feasible (count*size) (targetResult fields size false) := by
  rw [targetMiss count size fields s a small fit]
  constructor
  · intro ⟨k,h,v,_⟩
    have b := (firstFail count size fields k s h (distinct k h) small fit).mp v
    have lt := (covers fields (needed fields)).mp (by omega) fields[k] (List.getElem_mem h)
    omega
  · intro short
    obtain ⟨k,h,pre,bad⟩ := missing fields count short
    refine ⟨k,h,(firstFail count size fields k s h (distinct k h) small fit).mpr ⟨pre,bad⟩,?_⟩
    simp [targetResult,sourceResult,result,Nat.ne_of_lt h]

#print axioms targetHit
#print axioms targetMiss
#print axioms before
#print axioms passed
#print axioms oldValid
#print axioms allHit
#print axioms firstFail
#print axioms missing
#print axioms allMiss
end Sparse
