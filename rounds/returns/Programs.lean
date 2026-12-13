namespace Checked.Returns

-- Call frames and arithmetic below evaluate by kernel reduction. The
-- final bounds discharge both of the checked operations in the source.
theorem direct_ok (a : Nat) (ha : a < 2^16) :
    runCode direct [a] = some [a+65535,0,0] ∧ a+65535 < 2^32 ∧ a+65535 < 2^64 := by
  have hp : 2^129 < prime := by decide
  change some [(a+65535)%prime,0,0] = _ ∧ _
  rw [Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,by omega⟩

theorem choice_ok (a b : Nat) (ha : a < 256) (hb : b < 65536) (flag : Bool) :
    let x := if flag then a else b
    runCode choice [flag.toNat,b,a] = some [x+65535,0,0] ∧ x+65535 < 2^32 ∧ x+65535 < 2^64 := by
  have hp : 2^129 < prime := by decide
  cases flag
  · change some [(b+65535)%prime,0,0] = some [b+65535,0,0] ∧ b+65535 < 2^32 ∧ b+65535 < 2^64
    rw [Nat.mod_eq_of_lt (by omega)]
    exact ⟨rfl,by omega⟩
  · change some [(a+65535)%prime,0,0] = some [a+65535,0,0] ∧ a+65535 < 2^32 ∧ a+65535 < 2^64
    rw [Nat.mod_eq_of_lt (by omega)]
    exact ⟨rfl,by omega⟩

theorem chain_ok (a b : Nat) (ha : a < 256) (hb : b < 65536) :
    runCode chain [b,a] = some [b*256+a,0,0] ∧ b*256+a < 2^32 := by
  have hp : 2^129 < prime := by decide
  change some [((b*256)%prime+a)%prime,0,0] = _ ∧ _
  rw [Nat.mod_eq_of_lt (show b*256<prime by omega), Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,by omega⟩

theorem shared_ok (a b : Nat) (ha : a < 2^32) (hb : b < 2^32) :
    runCode shared [b,a] = some [a+b*2^32,a+b*2^32,0] ∧ a+b*2^32 < 2^64 := by
  have hp : 2^129 < prime := by decide
  let x := (a + (b*2^32)%prime)%prime
  change some [x,x,0] = _ ∧ _
  unfold x
  rw [Nat.mod_eq_of_lt (show b*2^32<prime by omega), Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,by omega⟩

theorem full_ok (a b : Nat) (ha : a < 2^128) (hb : b < 65536) (flag : Bool) :
    let x := if flag then a else b
    runCode full [flag.toNat,b,a] = some [x,0,0] ∧ x < 2^128 := by
  cases flag
  · exact ⟨rfl,by change b < 2^128; omega⟩
  · exact ⟨rfl,ha⟩

-- Array addresses are segment offsets. The wrapper returns a success
-- discriminant, the advanced descriptor and the converted integer.
theorem effects_ok (a b start stop : Nat) (ha : a < 256) (hb : b < 65536) :
    execute (assemble effects 0) 3 4 32 0 [stop,start,b,a] [] [] [] =
      some ([b*256+a,stop+3,start,0],[(stop,a),(stop+1,b),(stop+2,b*256+a)]) ∧
    b*256+a < 2^32 := by
  have hp : 2^129 < prime := by decide
  let x := ((b*256)%prime+a)%prime
  change some ([x,stop+3,start,0],[(stop,a),(stop+1,b),(stop+2,x)]) = _ ∧ _
  unfold x
  rw [Nat.mod_eq_of_lt (show b*256<prime by omega), Nat.mod_eq_of_lt (by omega)]
  exact ⟨rfl,by omega⟩

#print axioms effects_ok
#print axioms direct_ok
#print axioms choice_ok
#print axioms chain_ok
#print axioms shared_ok
#print axioms full_ok
end Checked.Returns
