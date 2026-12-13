"""Recognize the checked casts and transfer arguments in a single record loop."""
import re
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
B = 2**128
M = 10633823966279327296825105735305134080


def decode(text):
    # The constraints do not assume the hints. Delete hint annotations only.
    body = re.sub(r"%\{.*?%\}\n","",text,flags=re.S)
    rows={}
    for line in body.splitlines():
        op,offset=line.rsplit("; // ",1)
        pc=int(offset)
        if pc in rows or (rows and pc<=max(rows)):
            raise ValueError("Unordered or duplicate instruction")
        rows[pc]=op
    selected=set()
    def need(pc,expected):
        if rows.get(pc)!=expected:
            raise ValueError((pc,expected,rows.get(pc)))
        selected.add(pc)
    def interval(pc,end):
        if {i for i in rows if pc<=i<=end} != {i for i in selected if pc<=i<=end}:
            raise ValueError("Unknown instruction in checked interval")

    def cast(pc,bits,rc,fail):
        d=2**bits
        offset=B-(2*M-d+1)
        need(pc,"jmp rel 18 if [ap + 0] != 0, ap++")
        need(pc+2,f"[ap + -2] = [ap + 0] + {d}, ap++")
        need(pc+4,f"[ap + 2] = [ap + 0] * {M}, ap++")
        need(pc+6,"[ap + -2] = [ap + 1] + [ap + 0], ap++")
        need(pc+7,f"[ap + -1] = [[fp + -7] + {rc}], ap++")
        need(pc+8,f"[ap + 0] = [ap + -2] + {offset}, ap++")
        need(pc+10,f"[ap + -1] = [[fp + -7] + {rc+1}], ap++")
        need(pc+11,f"[ap + -5] = [[fp + -7] + {rc+2}]")
        need(pc+12,f"[ap + -5] = [ap + -1] + {B-1}")
        need(pc+14,f"jmp rel {fail-pc-14} if [ap + -1] != 0")
        need(pc+16,"[fp + -1] = [fp + -1] + 1")
        need(pc+18,f"[ap + -2] = [[fp + -7] + {rc}]")
        need(pc+19,f"[ap + 0] = [ap + -2] + {B-d}, ap++")
        need(pc+21,f"[ap + -1] = [[fp + -7] + {rc+1}]")
        return f"""
theorem actual{bits} (x : Nat) (hx : x < P) :
    (good x {B-d} ↔ x < 2^{bits}) ∧
    ((∃ q r, bad x {d} {offset} q r) ↔ 2^{bits} ≤ x) := by
  exact ⟨narrow x {d} (by decide) (by decide), malformed x {d} hx (by decide) (by decide)⟩
#print axioms actual{bits}
"""

    def outgoing(pc):
        ops=[]
        for i in range(5):
            m=re.fullmatch(r"\[ap \+ 0\] = \[([af]p) \+ -(\d+)\](?: \+ (\d+))?, ap\+\+",rows.get(pc,""))
            if not m:
                raise ValueError(pc)
            selected.add(pc)
            reg,back,offset=m.groups()
            ops.append(f".{reg} {back} {offset or 0}")
            pc+=2 if offset else 1
        need(pc,f"call rel {25-pc}")
        need(pc+2,"ret")
        return "["+", ".join(ops+[".call 25"])+"]"

    # Dispatch on the same immutable snapshot, then read the next two fields.
    need(25,"jmp rel 7 if [ap + 0] != 0, ap++")
    need(32,"[fp + -6] = [ap + 0] + 3920, ap++")
    need(34,"[ap + -1] = [[fp + -7] + 0]")
    need(35,"[fp + -4] = [ap + 0] + [fp + -5], ap++")
    need(36,"jmp rel 4 if [ap + -1] != 0")
    need(38,"jmp rel 142")
    need(40,"[ap + 0] = [[fp + -5] + 0], ap++")
    proof=cast(41,16,1,165)
    for pc,dest in ((63,159),(94,147)):
        start,end=("[fp + -5]","[fp + -4]") if pc==63 else ("[ap + -6]","[ap + -6]")
        need(pc,f"[ap + 0] = {start} + 1, ap++")
        need(pc+2,f"[ap + 0] = {end}, ap++")
        need(pc+3,"[ap + -1] = [ap + 0] + [ap + -2], ap++")
        need(pc+4,"jmp rel 4 if [ap + -1] != 0")
        need(pc+6,f"jmp rel {dest-pc-6}")
        need(pc+8,"[ap + 0] = [[ap + -3] + 0], ap++")
    proof+=cast(72,64,3,153)
    need(103,"jmp rel 13 if [ap + -1] != 0")
    plain=outgoing(105)
    need(116,"[ap + 1] = [fp + -3] + [ap + -7], ap++")
    need(117,"jmp rel 7 if [ap + -1] != 0, ap++")
    need(119,f"[ap + -1] = [ap + 0] + {B}, ap++")
    need(121,"[ap + -1] = [[fp + -7] + 5]")
    need(122,"jmp rel 13")
    need(124,"[ap + -1] = [[fp + -7] + 5]")
    active=outgoing(125)
    need(135,"call rel 67")
    need(202,f"[ap + 0] = {int.from_bytes(b'u128_add Overflow','big')}, ap++")
    for pc,rc,back,refund in ((147,5,15,1340),(153,6,17,1170),(159,3,9,2380),(165,4,11,2310)):
        need(pc,f"[ap + 0] = [fp + -7] + {rc}, ap++")
        need(pc+2,f"[ap + 0] = [ap + -{back}] + {refund}, ap++")
        if pc+4!=169:
            need(pc+4,f"jmp rel {169-pc-4}")
    need(169,"call rel 38")
    need(207,f"[ap + 0] = {int.from_bytes(b'bad record','big')}, ap++")
    interval(32,135)
    interval(147,169)
    proof+=f"""
theorem actualArguments :
    replay (enter false) {plain} = some (expected false) ∧
    replay (enter true) {active} = some (expected true) := by
  decide +kernel
#print axioms actualArguments
"""
    return proof,selected


def check(text):
    proof,selected=decode(text)
    lean=(HERE/"Cursor.lean").read_text()+"\nnamespace Cursor\n"+proof+"end Cursor\n"
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Replay.lean"
        file.write_text(lean)
        report=subprocess.check_output(["lean","-DwarningAsError=true","-M","750",file],
                                       text=True,timeout=120)
    assert "sorryAx" not in report and "_native" not in report
    for name in ("actualArguments","actual16","actual64","fuse","narrow","malformed","overflow"):
        assert f"Cursor.{name}'" in report
    print(report)
    changes=0
    for line in text.splitlines():
        match=re.search(r"; // (\d+)$",line)
        if not match or int(match[1]) not in selected:
            continue
        for token in re.finditer(r"-?\d+|\bap\b|\bfp\b|\+|\*|ret|call|jmp",line):
            term=token.group()
            other={"ap":"fp","fp":"ap","+":"*","*":"+","call":"jmp","jmp":"call","ret":"nop"}.get(term)
            if other is None:
                other=str(int(term)+1)
            new=line[:token.start()]+other+line[token.end():]
            try:
                record,_=decode(text.replace(line+"\n",new+"\n",1))
                if record==proof:
                    raise AssertionError((line,new))
            except ValueError:
                pass
            changes+=1
    print("Rejected changed instruction records",changes,"across",len(selected),"instructions")
