"""Decode the field operands and independently reconstruct their source schedules."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import capture
from fixtures import HERE, CASES as WIDTHS, fixture
from measure import digest

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean","../u256/Encode.lean",
       "Product.lean","Encode.lean")
PROGRAMS=("invoice_1","invoice_2","invoice_4","invoice_8","invoice_16","mixed","basket",
          "subtotal","quadratic","cubic","endpoint")


def source(name):
    widths=WIDTHS[name]
    n=len(widths)
    rows=[]
    def operation(mul,x,y):
        rows.append((mul,x,y))
        return n+len(rows)-1
    def add(x,y):
        return operation(False,x,y)
    def mul(x,y):
        return operation(True,x,y)
    if name=="subtotal":
        total=add(0,1)
        mul(total,total)
    elif name=="quadratic":
        mul(add(0,1),add(2,3))
    elif name in ("cubic","endpoint"):
        total=0
        for i in range(1,n):
            total=mul(total,i)
    else:
        total=mul(0,1)
        for i in range(2,n,2):
            total=add(total,mul(i,i+1))
    return rows


def decode(word,n,step):
    flags=word>>48
    mul=bool(flags & 64)
    if (flags & ~0x1A)!=(0x4840 if mul else 0x4820) or word&65535!=32768:
        raise ValueError("Expected arithmetic at AP")
    pair=[]
    for col,mask in ((1,2),(2,8)):
        offset=((word>>(16*col))&65535)-32768
        if flags&mask:
            i=n+2+offset
            if not 0<=i<n:
                raise ValueError("Reference outside the parameter list")
        else:
            i=n+step+offset
            if not n<=i<n+step:
                raise ValueError("Reference outside the existing results")
        pair.append(i)
    return (mul,*pair)


def render(rows):
    return str(rows).replace("True","true").replace("False","false")


def claim(name,program):
    widths=WIDTHS[name]
    n=len(widths)
    src=source(name)
    decoded=[decode(w,n,i) for i,w in enumerate(program["words"][:len(src)])]
    limits=[2**w-1 for w in widths]
    params=[f"x{i}" for i in range(n)]
    args="["+",".join(params)+"]"
    bounds=" ".join(f"(h{i}:x{i}≤{m})" for i,m in enumerate(limits))
    arithmetic=f"""
example ({" ".join(params)} : Nat) {bounds} (hi lo : Nat) :
    Product.source {args} {render(src)} = some (natural {args} {render(src)}) ∧
    (Word.LowSplit (result (field {args} {render(decoded)})) hi lo ↔
     hi = result (natural {args} {render(src)}) / R ∧
     lo = result (natural {args} {render(src)}) % R) := by
  apply corresponds _ {limits}
  · simp [within, *]
  · decide +kernel
  · decide +kernel
  · rfl
"""
    return arithmetic,src,decoded


def certify(name,program):
    arithmetic,src,decoded=claim(name,program)
    n=len(WIDTHS[name])
    code=render(decoded)
    count=len(decoded)
    words=program["words"]
    rep=f"bytecode {n} {code}"
    sites=list(map(tuple,program["offsets"]))
    proof=arithmetic+f"""
example : {rep} = {words} := by decide +kernel
example : sites {count} = {sites} := by decide +kernel
example : recipe = {json.dumps(program["hints"])} := by decide +kernel
"""
    bad=[]
    if name in ("invoice_2","cubic"):
        for offset in [0,1,2]+[count+i for i in (0,1,2,3,5,6,8,10,12,13,16,19,21,23,26,29,32,35,37,39)]:
            altered=words.copy()
            altered[offset]^=1
            bad.append(f"example : {rep} = {altered} := by decide +kernel")
        sites[0]=(count+1,1)
        bad.append(f"example : sites {count} = {sites} := by decide +kernel")
        text=program["hints"].copy()
        text[0]=text[0].replace("<","<=")
        bad.append(f"example : recipe = {json.dumps(text)} := by decide +kernel")
        # Corrupt the source value while retaining well formed instruction
        # encodings. The concrete witness breaks polynomial identity.
        for change in (1<<16, (32|64)<<48):
            altered=words.copy()
            altered[0] = altered[0]+change if change==1<<16 else altered[0]^change
            decoded=[decode(w,n,i) for i,w in enumerate(altered[:count])]
            vector=list(range(2,n+2))
            bad.append(f"""example : result (natural {vector} {render(src)}) =
    result (natural {vector} {render(decoded)}) := by decide +kernel""")
    return proof,bad


def checks(data):
    assert data["sources"]==capture.sources()
    assert set(data["programs"])==set(capture.CASES)
    proofs=[]
    rejects=[]
    for name in capture.CASES:
        a,b=[data["programs"][name][arm] for arm in "AB"]
        assert a["source"]==b["source"]==hashlib.sha256(fixture(name).encode()).hexdigest()
        print(name,len(a["words"]),len(b["words"]))
        if name in ("opaque","narrow"):
            assert a==b
        else:
            assert len(b["words"])<len(a["words"])
        if name in PROGRAMS:
            good,bad=certify(name,b)
            proofs.append(good)
            rejects.extend(bad)
    head="\n".join((HERE/name).read_text().removeprefix("import Std\n") for name in FILES)
    head+="\nopen Region Product Product.Encode\nset_option maxRecDepth 8192\nset_option maxHeartbeats 1800000\n"
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"Translation.lean"
        def run(code):
            path.write_text("import Std\n"+head+"\n".join(code))
            return subprocess.run(["lean","-j1","-M2200","-DwarningAsError=true",path],
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Product.Encode.corresponds" not in ok.stdout:
            raise ValueError(ok.stdout[1700:4400] if len(ok.stdout)>4400 else ok.stdout)
        bad=run(rejects)
        if bad.returncode==0 or bad.stdout.count("Tactic `decide` proved that the proposition")!=len(rejects):
            raise ValueError(bad.stdout[1800:3400])
        print("Certified",len(proofs),"programs and rejected",len(rejects),"mutations")
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(rejects),
                    lean=subprocess.check_output(["lean","--version"],text=True).strip())


def receipt():
    data=json.loads((HERE/"assembled.json").read_text())
    return dict(sources={f:digest(HERE/f) for f in (*FILES,"translation.py","assembled.json")},
                result=checks(data))


if __name__=="__main__":
    import sys
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if sys.argv[1:]:
        [out]=sys.argv[1:]
        proof=receipt()
        with Path(out).open("x") as fp:
            json.dump(proof,fp,indent=2,sort_keys=True)
            fp.write("\n")
    else:
        assert receipt()==json.loads((HERE/"proof.json").read_text())
