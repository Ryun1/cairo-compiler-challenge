"""Decode the admitted RC and arithmetic template for a packed bytes31 word."""
from pathlib import Path
import re
import tempfile

HERE=Path(__file__).resolve().parent
H=2**128
Q=2**123+17*2**64
P=H*Q+1

# Control, RC and wide-witness constraints. High/low witnesses are arbitrary
# field elements before their RC writes. Ignore divmod and comparison hints.
EXPECTED={
    0:"jmp rel 22 if [ap + 0] != 0, ap++",
    2:"[ap + 3] = [[fp + -4] + 0], ap++",
    3:"[ap + 3] = [[fp + -4] + 1], ap++",
    4:f"[ap + -2] = [ap + 1] * {H}, ap++",
    6:"[fp + -3] = [ap + -3] + [ap + 1], ap++",
    7:f"[ap + -3] = [ap + -1] + {-Q}, ap++",
    9:"jmp rel 6 if [ap + -4] != 0",
    11:f"[ap + -3] = [ap + -1] + {H-1}",
    13:"jmp rel 4",
    15:f"[ap + -3] = [ap + -2] + {H-Q}",
    17:"[ap + -3] = [[fp + -4] + 2]",
    18:"jmp rel 14 if [ap + -2] != 0",
    20:"[fp + -1] = [fp + -1] + 1",
    22:"[fp + -3] = [[fp + -4] + 0]",
    23:"ap += 5",
    25:"[ap + 0] = [fp + -4] + 1, ap++",
    27:"[ap + 0] = [fp + -3], ap++",
    28:"[ap + 0] = 0, ap++",
    30:"jmp rel 6",
    32:"[ap + 0] = [fp + -4] + 3, ap++",
    34:"[ap + 0] = [ap + -2], ap++",
    35:"[ap + 0] = [ap + -4], ap++",
    45:"ret",
}


def decode(code):
    if len(code)!=len(EXPECTED)+5 or not all(code[k]==line for k,line in EXPECTED.items()):
        raise ValueError("unsupported split control flow")
    # At the common join, AP-3 is the advanced RC pointer, AP-2 the low
    # limb, AP-1 the high limb (zero for a narrow input). Extract the
    # final three stack results as affine terms over either branch.
    stack=[(1,0,0,0),(0,1,0,0),(0,0,1,0)]
    for pc in (36,38,40,41,43):
        m=re.fullmatch(r"\[ap \+ 0\] = \[ap \+ (-\d+)\](?: ([*+]) (\d+))?, ap\+\+",code[pc])
        if not m:
            raise ValueError("unsupported assignment")
        x=stack[int(m[1])]
        if m[2]=="*":
            x=tuple((t*int(m[3]))%P for t in x)
        elif m[2]=="+":
            x=(*x[:3],(x[3]+int(m[3]))%P)
        stack.append(x)
    if stack[-3]!=(1,0,0,0):
        raise ValueError("range-check output")
    return stack[-2:]


def prove(lean):
    text=(HERE/"stream_after.casm").read_text()
    body={}
    for s,p in re.findall(r"^(.+); // (\d+)$",text,re.M):
        if 500<=int(p)<=545:
            body[int(p)-500]=s
    expected=decode(body)
    head,tail=expected
    assert head[0]==tail[0]==0
    def term(row):
        _,lo,hi,n=row
        return f"x/H * {hi} + x%H * {lo} + {n}"
    actual=f"""
namespace Bytes
theorem emitted (x : Nat) (hx : x < 256^31) :
    load x 31 = (({term(head)}) % P, ({term(tail)}) % P) := by
  rw [direct_full x hx]
  have hi := high_width x hx
  have lo : x % H < H := Nat.mod_lt _ (by decide)
  simp only [Nat.mul_zero, Nat.add_zero, Nat.zero_add]
  rw [Nat.mod_eq_of_lt (by unfold H P at *; omega : x / H * {head[2]} + {head[3]} < P)]
  rw [Nat.mod_eq_of_lt (by unfold H P at *; omega : x % H * {tail[1]} + {tail[3]} < P)]
#print axioms emitted
end Bytes
"""
    with tempfile.TemporaryDirectory() as tmp:
        output=Path(tmp)/"Packed.lean"
        output.write_text((HERE/"Bytes.lean").read_text()+actual)
        lean(output,11)
    attempts=0
    for pc,line in body.items():
        for m in re.finditer(r"-?\d+",line):
            for delta in (-1,1):
                new=line[:m.start()]+str(int(m[0])+delta)+line[m.end():]
                attempts+=1
                try:
                    assert decode({**body,pc:new})!=expected
                except (KeyError,IndexError,ValueError):
                    pass
    print(len(body),"instructions",attempts,"changed integer operands rejected or different")
