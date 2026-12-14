"""Bind complete changed words, PCs and hint strings to the proven plan."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import capture
from fixtures import HERE,CASES
from measure import digest
from models import FILES,bound

EXTRA=("../u256/Encode.lean","Encode.lean")
START=151
CALL=41
PANIC_LENGTH=12
RET=2345108766317314046


def vectors(name,outputs):
    a,b=[outputs[k] for k in "AB"]
    assert a["source"]==b["source"]==hashlib.sha256(capture.fixture(name).encode()).hexdigest()
    # The standalone CLI retains the generic helper as a separate root.
    # It still ends at the same ret and has one relative call relocation.
    for row in (a,b):
        assert row["words"][START-1]==RET
        assert row["words"][CALL]==1226245742482522112
        assert row["words"][CALL+1]+CALL==len(row["words"])-PANIC_LENGTH
        assert len(row["offsets"])==len(row["hints"])
    for pc in range(START):
        if pc!=CALL+1:
            assert a["words"][pc]==b["words"][pc]
    assert a["offsets"][:11]==b["offsets"][:11]
    assert a["hints"][:11]==b["hints"][:11]
    assert a["offsets"][10][0]<START<=a["offsets"][11][0]
    assert a["words"][-PANIC_LENGTH:]==b["words"][-PANIC_LENGTH:]
    return b["words"][START:],list(map(tuple,b["offsets"][11:])),b["hints"][11:]


def claims(data):
    proofs=[]
    reject=[]
    stats={}
    for name,(width,k) in CASES.items():
        cap,root=bound(k or 2**width-1)
        weight="none" if k is None else f"(some {k})"
        variant=str(root).lower()
        selector=f"{weight} {cap} {variant}"
        words,pcs,hints=vectors(name,data["programs"][name])
        expected=(f"body {selector}",f"sites {weight} {variant}",f"recipe {selector}")
        stats[name]=[len(words),len(pcs),cap,root]
        for label,payload in zip(expected,(words,pcs,hints),strict=True):
            def goal(values):
                text=json.dumps(values) if label.startswith("recipe") else str(values)
                return f"example : {label} = {text} := by decide +kernel"
            proofs.append(goal(payload))
            # Probe both call-site jumps, divisor guard, division, narrowing,
            # panic and return. Exercise every hint and PC in every accepted plan.
            indices=(0,1,5,13,17,24,47,64,82,len(payload)-11,len(payload)-1) if payload is words else range(len(payload))
            for i in indices:
                edited=payload.copy()
                if payload is words:
                    edited[i]^=1
                elif payload is pcs:
                    edited[i]=(edited[i][0]+1,1)
                else:
                    edited[i]=edited[i].replace("ap +","fp +",1)
                assert edited!=payload
                reject.append(goal(edited))
    return proofs,reject,stats


def receipt():
    data=json.loads((HERE/"assembled.json").read_text())
    assert data["sources"]==capture.sources()
    proofs,negative,stats=claims(data)
    head="import Std\n"+"\n".join((HERE/f).read_text().removeprefix("import Std\n")
                                   for f in (*FILES,*EXTRA))
    head+="\nopen Weighted.Encode\nset_option maxRecDepth 4096\n"
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"Translation.lean"
        def run(claims):
            path.write_text(head+"\n".join(claims))
            return subprocess.run(["lean","-j1","-M1600","-DmaxErrors=256","-DwarningAsError=true",path],
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=420)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Weighted.exact" not in ok.stdout:
            raise ValueError(ok.stdout[:1800])
        bad=run(negative)
        if not bad.returncode or bad.stdout.count("error:")!=len(negative) or bad.stdout.count("Tactic `decide` proved that the proposition")!=len(negative):
            raise ValueError((bad.stdout[-1000:],bad.stdout.count("error:"),len(negative)))
    files=(*FILES,*EXTRA,"translation.py","models.py","assembled.json")
    return dict(positive=len(proofs),negative=len(negative),stats=stats,
                claims=hashlib.sha256("\n".join(proofs+negative).encode()).hexdigest(),
                sources={f:digest(HERE/f) for f in files})


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data=receipt()
    if sys.argv[1:]:
        [dest]=sys.argv[1:]
        with Path(dest).open("x") as out:
            json.dump(data,out,sort_keys=True,indent=2)
            out.write("\n")
    else:
        assert data==json.loads((HERE/"proof.json").read_text())
    print(data["positive"],data["negative"])
