"""Validate selected guards, successful record paths and all four back edges."""
from pathlib import Path
import re
import subprocess
import tempfile

from cases import HERE

W=2**128
A=2**123+17*2**64


def decode(text):
    code={}
    for line in re.sub(r"%\{.*?%\}\n","",text,flags=re.S).splitlines():
        op,pc=line.rsplit("; // ",1)
        i=int(pc)
        if code and i<=next(reversed(code)):
            raise ValueError(i)
        code[i]=op
    seen=set()
    def need(i,op):
        if code.get(i)!=op:
            raise ValueError((i,op,code.get(i)))
        seen.add(i)
    def narrow(i,bits,fail,rc,back=0):
        def addr(distance,k):
            return f"[[ap + -{distance}] + {k}]" if back else f"[[fp + -7] + {k}]"
        t=2**bits
        need(i,"jmp rel 18 if [ap + 0] != 0, ap++")
        need(i+2,f"[ap + -2] = [ap + 0] + {t}, ap++")
        need(i+4,f"[ap + 2] = [ap + 0] * {A}, ap++")
        need(i+6,"[ap + -2] = [ap + 1] + [ap + 0], ap++")
        need(i+7,f"[ap + -1] = {addr(back+3,rc)}, ap++")
        need(i+8,f"[ap + 0] = [ap + -2] + {W-(2*A+1-t)}, ap++")
        need(i+10,f"[ap + -1] = {addr(back+5,rc+1)}, ap++")
        need(i+11,f"[ap + -5] = {addr(back+6,rc+2)}")
        need(i+12,f"[ap + -5] = [ap + -1] + {W-1}")
        need(i+14,f"jmp rel {fail-i-14} if [ap + -1] != 0")
        need(i+16,"[fp + -1] = [fp + -1] + 1")
        need(i+18,f"[ap + -2] = {addr(back,rc)}")
        need(i+19,f"[ap + 0] = [ap + -2] + {W-t}, ap++")
        need(i+21,f"[ap + -1] = {addr(back+1,rc+1)}")
    def wide(i,back,fail):
        def addr(delta,k):
            return f"[[ap + -{9+delta}] + {k+1}]" if back==5 else f"[[fp + -7] + {k+2}]"
        need(i,"jmp rel 22 if [ap + 0] != 0, ap++")
        need(i+2,f"[ap + 3] = {addr(0,0)}, ap++")
        need(i+3,f"[ap + 3] = {addr(1,1)}, ap++")
        need(i+4,f"[ap + -2] = [ap + 1] * {W}, ap++")
        need(i+6,f"[ap + -{back+3}] = [ap + -3] + [ap + 1], ap++")
        need(i+7,f"[ap + -3] = [ap + -1] + -{A}, ap++")
        need(i+9,"jmp rel 6 if [ap + -4] != 0")
        need(i+11,f"[ap + -3] = [ap + -1] + {W-1}")
        need(i+13,"jmp rel 4")
        need(i+15,f"[ap + -3] = [ap + -2] + {W-A}")
        need(i+17,f"[ap + -3] = {addr(5,2)}")
        need(i+18,f"jmp rel {fail-i-18} if [ap + -2] != 0")
        need(i+20,"[fp + -1] = [fp + -1] + 1")
        need(i+22,f"[ap + -{back}] = {addr(0,0)}")
    need(24,"[fp + -4] = [ap + 0] + [fp + -5], ap++")
    narrow(25,64,267,0)
    need(47,f"[ap + 0] = [ap + -3] * {2**64-1}, ap++")
    need(49,"[ap + 0] = [fp + -3] + [ap + -1], ap++")
    wide(50,2,275)
    for i,delta in [(73,3),(267,3),(275,5)]:
        need(i,f"[ap + 0] = [fp + -7] + {delta}, ap++")
        for j in range(4):
            need(i+2+j,f"[ap + 0] = [fp + -{6-j}], ap++")
    need(273,"jmp rel 8")
    wide(210,5,243)
    for off,shift in ((0,0),(202,22)):
        need(79+off,"jmp rel 7 if [ap + 0] != 0, ap++")
        need(86+off,f"[ap + -5] = [ap + 0] + {3820 if off else 3450}, ap++")
        need(88+off,"[ap + -1] = [[ap + -7] + 0]")
        need(89+off,"[ap + -4] = [ap + 0] + [ap + -5], ap++")
        need(90+off,"jmp rel 4 if [ap + -1] != 0")
        need(92+off,f"jmp rel {118+shift}")
        need(94+off,"[ap + 0] = [[ap + -6] + 0], ap++")
        narrow(95+off,32,195+off+shift,1,10)
        narrow(126+off,64,183+off+shift,3,16)
        for i,b,d in [(117,9,66),(148,6,23)]:
            need(i+off,f"[ap + 0] = [ap + -{b}] + 1, ap++")
            need(i+off+2,f"[ap + 0] = [ap + -{b}], ap++")
            need(i+off+3,"[ap + -1] = [ap + 0] + [ap + -2], ap++")
            need(i+off+4,"jmp rel 4 if [ap + -1] != 0")
            need(i+off+6,f"jmp rel {d+shift}")
            need(i+off+8,"[ap + 0] = [[ap + -3] + 0], ap++")
        need(157+off,f"jmp rel {12 if off else 11} if [ap + -1] != 0")
    need(371,"[ap + 1] = [ap + -17] + [ap + -7], ap++")
    need(372,"jmp rel 7 if [ap + -1] != 0, ap++")
    need(374,f"[ap + -1] = [ap + 0] + {W}, ap++")
    need(376,"[ap + -1] = [[ap + -24] + 5]")
    need(377,"jmp rel 12")
    need(379,"[ap + -1] = [[ap + -23] + 5]")
    proof=["namespace Checked.Reduction"]
    for i,cold,paid in [(159,"false","false"),(168,"false","true"),(361,"true","false"),(380,"true","true")]:
        name=f"transfer{i}"
        ops=[]
        for j in range(5):
            row=code.get(i,"")
            m=re.fullmatch(r"\[ap \+ 0\] = \[ap \+ -(\d+)\](?: \+ (?:(\d+)|\[ap \+ -(\d+)\]))?, ap\+\+",row)
            if not m:
                raise ValueError((i,row))
            seen.add(i)
            ops.append(f".add {m[1]} {m[3]}" if m[3] else f".copy {m[1]} {m[2] or 0}")
            i+=2 if m[2] else 1
        m=re.fullmatch(r"jmp rel -(\d+)",code.get(i,""))
        if not m:
            raise ValueError(i)
        seen.add(i)
        ops.append(f".jump {i-int(m[1])}")
        proof.append(f"theorem {name} : rewind (stack {cold} {paid}) [{', '.join(ops)}] = some (expected {cold} {paid}) := by decide\n#print axioms {name}")
    for lo,hi in [(24,79),(86,175),(210,232),(267,281),(288,387)]:
        if any(k not in seen for k in code if lo<=k<=hi):
            raise ValueError("Unchecked instruction inside selected interval")
    proof.append("end Checked.Reduction")
    return "\n".join(proof),seen


def check():
    raw=(HERE/"budget256.casm").read_text()
    proof,seen=decode(raw)
    library=[HERE.parent/"sumproof"/n for n in ("Casts.lean","Sum.lean","Headroom.lean")]
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/"Proof.lean"
        source.write_text("\n".join(p.read_text() for p in library+[HERE/"Filtered.lean"])+"\n"+proof+"\n")
        out=subprocess.check_output(["lean","-j2","-M1200","-DwarningAsError=true",source],text=True,timeout=180)
    assert not ("sorryAx" in out or "_native" in out)
    for name in ("admissible","gates_exact","guardedFilter","transfer159","transfer168","transfer361","transfer380"):
        assert f"'Checked.Reduction.{name}'" in out
    count=0
    for line in raw.splitlines():
        pc=re.search(r"; // (\d+)$",line)
        if not pc or int(pc[1]) not in seen:
            continue
        for token in re.finditer(r"-?\d+|\bap\b|\bfp\b|\+|\*",line):
            alt={"ap":"fp","fp":"ap","+":"*","*":"+"}.get(token[0])
            if alt is None:
                alt=str(int(token[0])+1)
            change=line[:token.start()]+alt+line[token.end():]
            try:
                modified,_=decode(raw.replace(line+"\n",change+"\n",1))
            except ValueError:
                pass
            else:
                assert modified!=proof
            count+=1
    print(out)
    print("Rejected mutation or changed proof obligation",count,"over",len(seen),"instructions")


if __name__=="__main__":
    check()
