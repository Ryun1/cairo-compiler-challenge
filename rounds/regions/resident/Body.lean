import Std

namespace Resident

variable {Word Felt Hint Key : Type}

-- Assembly has already encoded the words of each instruction. Indices are
-- offsets in field words rather than counts of instructions. Constant
-- segments, including their leading ret words, belong to the body.
structure Insn (W H : Type) where
  words : List W
  hints : List H

def encode (xs : List (Insn Word Hint)) : List Word := xs.flatMap Insn.words

def atPc (pc : Nat) : List (Insn Word Hint) → List (Nat × List Hint)
  | [] => []
  | i :: rest =>
    let tail := atPc (pc + i.words.length) rest
    if i.hints.isEmpty then tail else (pc, i.hints) :: tail

def shift (n : Nat) (entries : List (Nat × List Hint)) :=
  entries.map (fun (p, hs) => (n + p, hs))

theorem shifted (pc n : Nat) (xs : List (Insn Word Hint)) :
    atPc (n + pc) xs = shift n (atPc pc xs) := by
  induction xs generalizing pc with
  | nil => rfl
  | cons i rest ih =>
    rw [atPc, atPc, Nat.add_assoc, ih]
    cases i.hints.isEmpty <;> simp [shift]

theorem composition (pc : Nat) (header body : List (Insn Word Hint)) :
    atPc pc (header ++ body) =
      atPc pc header ++ atPc (pc + (encode header).length) body := by
  induction header generalizing pc with
  | nil => simp [encode, atPc]
  | cons i rest ih =>
    simp only [List.cons_append, atPc, ih]
    cases i.hints.isEmpty <;> simp [encode, Nat.add_assoc]

theorem hints (header body : List (Insn Word Hint)) :
    atPc 0 (header ++ body) =
      atPc 0 header ++ shift (encode header).length (atPc 0 body) := by
  rw [composition, ←shifted]
  simp

theorem fields (toFelt : Word → Felt) (header body : List (Insn Word Hint))
    (segments footer : List Word) :
    (encode (header ++ body) ++ segments ++ footer).map toFelt =
      (encode header).map toFelt ++ (encode body ++ segments).map toFelt ++ footer.map toFelt := by
  simp [encode]

-- A hint name is not assumed injective. The original dictionary takes
-- the last write, including within a single instruction's hint list.
def lastFor [DecidableEq Key] (key : Hint → Key) (k : Key) (xs : List Hint) : Option Hint :=
  xs.foldl (fun old h => if key h = k then some h else old) none

theorem writes [DecidableEq Key] (key : Hint → Key) (k : Key)
    (xs : List Hint) (initial : Option Hint) :
    xs.foldl (fun old h => if key h = k then some h else old) initial =
      (lastFor key k xs).or initial := by
  induction xs generalizing initial with
  | nil => rfl
  | cons h rest ih =>
    unfold lastFor
    rw [List.foldl_cons, List.foldl_cons, ih, ih]
    cases lastFor key k rest <;> by_cases hk : key h = k <;> simp [hk]

theorem names [DecidableEq Key] (key : Hint → Key) (k : Key) (header body : List Hint) :
    lastFor key k (header ++ body) =
      (lastFor key k body).or (lastFor key k header) := by
  unfold lastFor
  rw [List.foldl_append]
  exact writes key k body _

#print axioms shifted
#print axioms composition
#print axioms hints
#print axioms fields
#print axioms writes
#print axioms names
end Resident
