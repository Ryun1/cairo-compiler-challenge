"""Check the whole multiplication, split, checked continuation and hints."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import models
import assembled
from fixtures import CASES,HERE,R
from measure import digest

EXTRA=("../u256/Encode.lean","Encode.lean")


def claims(data):
    proofs=[]
    reject=[]
    for name,(width,k) in CASES.items():
        for wide in (False,True):
            label=("full_" if wide else "checked_")+name
            a,b=[data["programs"][label][arm] for arm in "AB"]
            source=assembled.fixture(name,wide)
            assert a["source"]==b["source"]==hashlib.sha256(source.encode()).hexdigest()
            maximum=k or 2**width-1
            if (R-1)*maximum>=2**251:
                assert a==b
                continue
            variant=str(wide).lower()
            rate=f"(some {k})" if k else "none"
            words=b["words"]
            pcs=list(map(tuple,b["offsets"]))
            hints=b["hints"]
            assert words!=a["words"] and len(hints)==len(pcs)
            for key,values in ((f"code {rate} {variant}",words),
                               (f"sites {rate} {variant}",pcs),(f"recipe {variant}",hints)):
                def goal(payload):
                    text=json.dumps(payload) if values is hints else str(payload)
                    return f"example : {key} = {text} := by decide +kernel"
                proofs.append(goal(values))
                indices=[0,1,6,9,17,20,27,30,len(words)-1] if values is words else range(len(values))
                if values is words and not wide:
                    indices.extend((37,47,57))
                for i in indices:
                    edited=values.copy()
                    if values is words:
                        edited[i]^=1
                    elif values is pcs:
                        edited[i]=(edited[i][0]+1,1)
                    else:
                        edited[i]=edited[i].replace("ap +","fp +",1)
                    assert edited!=values
                    reject.append(goal(edited))
    return proofs,reject


def receipt():
    data=json.loads((HERE/"assembled.json").read_text())
    assert data["sources"]==assembled.sources()
    proofs,negative=claims(data)
    head="import Std\n"+"\n".join((HERE/f).read_text().removeprefix("import Std\n")
                                   for f in (*models.FILES,*EXTRA))
    head+="\nopen Limbs.Encode\nset_option maxRecDepth 4096\n"
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"Translation.lean"
        def run(claims):
            path.write_text(head+"\n".join(claims))
            return subprocess.run(["lean","-j1","-M1600","-DmaxErrors=256","-DwarningAsError=true",path],
                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=420)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Limbs.sequence" not in ok.stdout:
            raise ValueError(ok.stdout[-1600:])
        bad=run(negative)
        if not bad.returncode or bad.stdout.count("error:")!=len(negative) or bad.stdout.count("Tactic `decide` proved that the proposition")!=len(negative):
            raise ValueError((bad.stdout[-1200:],bad.stdout.count("error:"),len(negative)))
    files=(*models.FILES,*EXTRA,"codecheck.py","models.py","assembled.json")
    return dict(positive=len(proofs),negative=len(negative),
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
