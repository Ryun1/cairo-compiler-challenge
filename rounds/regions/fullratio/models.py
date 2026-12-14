"""Kernel-check all full-width decompositions and exhaust the eight-bit model."""
from collections import Counter
import hashlib
import json
from math import isqrt
from pathlib import Path
import subprocess
import sys
import tempfile

from fixtures import HERE, P, R, K, C, vectors
from measure import digest

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean",
       "../commission/Ratio.lean","../weighted/Weighted.lean","../linerates/Context.lean","Digits.lean")


def verify():
    body="\n".join((HERE/f).read_text().removeprefix("import Std\n") for f in FILES)
    text="import Std\n"+body
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"Model.lean"
        path.write_text(text)
        proof=subprocess.run(["lean","-j1","-M1600","-DwarningAsError=true",path],
                    text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        if proof.returncode or "sorryAx" in proof.stdout or "Digits.exact" not in proof.stdout:
            raise ValueError(proof.stdout[-2800:])
    return dict(source=hashlib.sha256(text.encode()).hexdigest(),axioms=proof.stdout,
                lean=subprocess.check_output(["lean","--version"],text=True).strip())


def simulate(k,r,x,y,d):
    if d==0:
        return "zero"
    target=x*y//d
    hi,lo=divmod(x,k)
    c,b=divmod(lo*y,k)
    a=hi*y+c
    assert a*k+b==x*y and a<=k*r-2*k
    if d<k and a>=r:
        assert target>=r
        return "early"
    q,s=divmod(a,d)
    tail=s*k+b
    assert tail<(r if d<k else k*r)
    t=tail//d
    assert q<r and t<k and q*k+t==target
    return ("small" if d<k else "large")+("_over" if target>=r else "_ok")


def receipt():
    maxima=(K*R-2*K,K*R-K-1)
    assert all(R*(a//K+1)>=P and isqrt(a)+1==C for a in maxima)
    totals=Counter(simulate(16,256,x,y,d) for x in range(256)
                  for y in range(256) for d in range(256))
    arch=Counter(simulate(K,R,x,y,d) for _,examples in vectors() for x,y,d in examples)
    arch["zero"]+=sum(simulate(K,R,x,R-1,0)=="zero" for x in (0,1,R-1))
    assert totals.keys()==arch.keys() and len(totals)==6 and sum(totals.values())==2**24
    return dict(sources={f:digest(HERE/f) for f in (*FILES,"models.py","fixtures.py")},
                proof=verify(),finite=totals,full=arch)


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
        assert data==json.loads((HERE/"models.json").read_text())
    print(data["finite"],data["full"])
