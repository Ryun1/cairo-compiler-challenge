import Std

namespace Sizing

-- Exactly the four immediate operand positions accepted by Relocation::apply.
inductive Immediate where
  | call | jump | jnz | assertBin
deriving DecidableEq

inductive Body where
  | unchanged (words : Nat)
  | fixup (position : Immediate) (value : Int) (target : Nat)
deriving DecidableEq

def width : Body → Nat
  | .unchanged words => words
  | .fixup .. => 2

-- The target map stands for the final lookup through statement starts, segment,
-- circuit and constant offsets. Its values can be arbitrary; jumps can be backward.
def relocate (lookup : Nat → Nat) (pc : Nat) : Body → Body
  | .unchanged words => .unchanged words
  | .fixup pos x id => .fixup pos (x + ((lookup id : Int) - pc)) id

theorem immediate (lookup : Nat → Nat) (pc : Nat) (i : Body) :
    width (relocate lookup pc i) = width i := by
  cases i <;> rfl

-- Each valid fixup is attached to its instruction in increasing local index order.
def full (lookup : Nat → Nat) : Nat → List Body → List Body
  | _, [] => []
  | pc, i :: rest =>
    let linked := relocate lookup pc i
    linked :: full lookup (pc + width linked) rest

def size (xs : List Body) := (xs.map width).sum

-- Running offset, before resolving any targets.
def stream (pc : Nat) (xs : List Body) := xs.foldl (fun n i => n + width i) pc

theorem words (lookup : Nat → Nat) (pc : Nat) (xs : List Body) :
    stream pc xs = pc + size (full lookup pc xs) := by
  induction xs generalizing pc with
  | nil => simp [stream, size, full]
  | cons i rest ih =>
    change stream (pc + width i) rest = _
    rw [ih]
    simp [size, full, immediate, Nat.add_assoc]

def keep (i : Body) : Bool := match i with
  | .unchanged _ => false
  | .fixup .. => true

-- Compact pending list, resolved after the validated constant segments are known.
def pending : Nat → List Body → List (Nat × Body)
  | _, [] => []
  | pc, i :: rest =>
    let tail := pending (pc + width i) rest
    if keep i then (pc, i) :: tail else tail

theorem sparse (lookup : Nat → Nat) (pc : Nat) (xs : List Body) :
    (pending pc xs).map (fun (p, i) => relocate lookup p i) =
      (full lookup pc xs).filter keep := by
  induction xs generalizing pc with
  | nil => rfl
  | cons i rest ih =>
    have h : keep (relocate lookup pc i) = keep i := by cases i <;> rfl
    cases hi : keep i <;>
      simp only [pending, full, immediate, List.filter_cons, h, hi, Bool.false_eq_true,
        ↓reduceIte, List.map_cons, ih]

-- Prefixes include empty statements. Therefore their end offsets are identical
-- and the final constant-segment budget check has the same available space.
def starts (pc : Nat) : List (List Body) → List Nat
  | [] => [pc]
  | xs :: rest => pc :: starts (stream pc xs) rest

def linkedStarts (lookup : Nat → Nat) (pc : Nat) : List (List Body) → List Nat
  | [] => [pc]
  | xs :: rest => pc :: linkedStarts lookup (pc + size (full lookup pc xs)) rest

theorem prefixes (lookup : Nat → Nat) (pc : Nat) (blocks : List (List Body)) :
    starts pc blocks = linkedStarts lookup pc blocks := by
  induction blocks generalizing pc with
  | nil => rfl
  | cons xs rest ih =>
    rw [starts, linkedStarts, words lookup pc xs, ih]

theorem dummy (lookup : Nat → Nat) (xs : List Body) (n : Nat)
    (body : Nat) (h : size (full lookup 0 xs) = body + n * 3) :
    stream 0 xs - n * 3 = body := by
  rw [words lookup 0 xs, h]
  omega

#print axioms immediate
#print axioms words
#print axioms sparse
#print axioms prefixes
#print axioms dummy
end Sizing
