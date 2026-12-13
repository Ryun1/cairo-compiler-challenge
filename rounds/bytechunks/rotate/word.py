"""Decode the two RC split templates and recover the arithmetic between them.

The first RC writes of a wide branch constrain the high and low limbs.
The third write bounds the high limb or forces low=0 at the field edge.
Hints are erased before decoding. The generated theorem quantifies over
all witnesses for both splits.
"""
from pathlib import Path
import re
import tempfile
from boundary import HOME
from full import EXPECTED

SHIFT=2591
END=2668
START2=2628


def code(text):
    ops={}
    for line in re.sub(r"%\{.*?%\}\n","",text,flags=re.S).splitlines():
        op,offset=line.rsplit("; // ",1)
        i=int(offset)
        if ops and i<=next(reversed(ops)):
            raise ValueError(i)
        ops[i]=op
    return ops


def template(second):
    # The two uses differ in register allocation. Both drop the low
    # limb after checking it and return [rc', hi] at the join.
    base="[ap + -5]" if second else "[fp + -5]"
    value="[ap + -2]" if second else "[fp + -4]"
    update="[ap + -10]" if second else base
    ops={k:v for k,v in EXPECTED.items() if k<18 and k not in (2,3,6,17)}
    ops.update({
        2:f"[ap + 3] = [{base} + 0], ap++",
        3:"[ap + 3] = [{} + 1], ap++".format("[ap + -6]" if second else base),
        6:"{} = [ap + -3] + [ap + 1], ap++".format("[ap + -5]" if second else value),
        17:f"[ap + -3] = [{update} + 2]",
        18:"jmp rel 13 if [ap + -2] != 0",
        20:"[fp + -1] = [fp + -1] + 1",
        22:f"{value} = [{base} + 0]",
        23:"ap += 5",
        25:f"[ap + 0] = {update} + 1, ap++",
        27:"[ap + 0] = 0, ap++",
        29:"jmp rel 5",
        31:f"[ap + 0] = {update} + 3, ap++",
        33:"[ap + 0] = [ap + -3], ap++",
    })
    return ops


def decode(ops):
    admitted={2625,2626,2662,2663,2665,2666,2667,2668}
    for start in SHIFT,START2:
        for i,op in template(start==START2).items():
            if ops.get(start+i)!=op:
                raise ValueError("unsupported split",start+i)
            admitted.add(start+i)
    if set(ops)!=admitted or ops[END]!="ret":
        raise ValueError("unexpected shift instructions")
    # FP=0, first AP movement 8. No private witness cells are addressable.
    stack={-4:"x",-3:"(256^d)",6:"rc1",7:"h1"}
    ap=8
    def read(cell):
        if cell.isnumeric():
            return cell
        m=re.fullmatch(r"\[(ap|fp) \+ (-?\d+)\]",cell)
        if not m:
            raise ValueError(cell)
        return stack[int(m[2])+(ap if m[1]=="ap" else 0)]
    def assign(pc):
        nonlocal ap
        line=ops[pc]
        m=re.fullmatch(r"\[ap \+ 0\] = (\[.+?\])(?: \* (.+))?, ap\+\+",line)
        if m:
            t=read(m[1])
            if m[2]:
                t=f"({t}*{read(m[2])}%P)"
        else:
            m=re.fullmatch(r"(\[.+?\]) = \[ap \+ 0\] \+ (\[.+?\]), ap\+\+",line)
            if not m:
                raise ValueError(line)
            t=f"(delta {read(m[1])} {read(m[2])})"
        stack[ap]=t
        ap+=1
    assign(2625)
    assign(2626)
    if stack[ap-4]!="rc1":
        raise ValueError("second RC input")
    product=stack[ap-1]
    # After the split branch witness, [ap-5] refers to rc1 and
    # [ap-2] to product. At the common join [ap-2..ap] are rc2,h2.
    ap+=8
    stack[ap-2]="rc2"
    stack[ap-1]="h2"
    for pc in (2662,2663,2665,2666,2667):
        assign(pc)
    if ap!=23 or stack[ap-3]!="rc2":
        raise ValueError("bad return frame")
    return product,stack[ap-2],stack[ap-1]


def generated(product,high,low):
    return f"""
namespace Bytes
-- Terms extracted from the admitted program at offsets {SHIFT}..{END}.
theorem emitted_shift (x d h1 l1 r1 h2 l2 r2 : Nat)
    (hx : x < B) (hd : d ≤ 15)
    (first : witness x h1 l1 r1)
    (second : witness {product} h2 l2 r2) :
    {high} = top x d ∧ {low} = carry x d ∧
    (r1+r2 = 2 ∨ r1+r2 = 4 ∨ r1+r2 = 6) := by
  have f := (witness_iff _ _ _ _ (Nat.lt_trans hx (by decide : B < P))).mp first
  have g := (witness_iff _ _ _ _ (Nat.mod_lt _ (by decide : P > 0))).mp second
  have values : {high} = top x d ∧ {low} = carry x d := by
    rw [g.1, f.1]
    exact ⟨splitHigh_correct x d hx hd,splitLow_correct x d hx hd⟩
  refine ⟨values.1,values.2,?_⟩
  rw [f.2.2,g.2.2]
  split <;> split <;> decide

#print axioms emitted_shift
end Bytes
"""


def slice_word(ops):
    return {pc:op for pc,op in ops.items() if SHIFT<=pc<=END}


def prove(lean):
    ops=slice_word(code((HOME/"stream.casm").read_text()))
    terms=decode(ops)
    print("Shift",len(ops),"instructions",*terms)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"Rotation.lean"
        p.write_text((HOME.parent/"Bytes.lean").read_text()+
                     (HOME.parent/"suffix/Aligned.lean").read_text()+
                     (HOME/"Rotate.lean").read_text()+generated(*terms))
        lean(p,35)
    refused=changed=0
    for pc,op in ops.items():
        for m in re.finditer(r"-?\d+",op):
            for delta in (-1,1):
                new=op[:m.start()]+str(int(m[0])+delta)+op[m.end():]
                try:
                    result=decode({**ops,pc:new})
                except (ValueError,KeyError):
                    refused+=1
                    continue
                assert terms!=result,(pc,new)
                changed+=1
    print("Shift mutations",refused,"rejected",changed,"changed")
