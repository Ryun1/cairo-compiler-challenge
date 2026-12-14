"""Check every limb and carry by reduction, full vectors and Lean proofs."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

from fixtures import HERE,K,products,quotes
from measure import digest

FILES=("../commission/Ratio.lean","../../divisioncheck/Facts.lean","Mixed.lean")


def theorem():
    text="\n".join((HERE/name).read_text() for name in FILES)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"Product.lean"
        p.write_text(text)
        result=subprocess.run(["lean","-j1","-M1600","-DwarningAsError=true",p],text=True,
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        if result.returncode or "sorryAx" in result.stdout or "Mixed.correct" not in result.stdout:
            raise RuntimeError(result.stdout[-2600:])
    return dict(tool=subprocess.check_output(["lean","--version"],text=True).strip(),
                claims=result.stdout,source=hashlib.sha256(text.encode()).hexdigest())


def simulate(k,x,y):
    r=k*k
    assert 0<=x<r*r and 0<=y<r*r
    b,a=divmod(x,r)
    v,u=divmod(y,r)
    ah,al=divmod(a,k)
    bh,bl=divmod(b,k)
    low=(al*u,al*v+bl*u,bl*v)
    high=(ah*u,ah*v+bh*u,bh*v)
    digits=[]
    carry=0
    over=False
    for i,(m,lo,hi,cap) in enumerate(zip((1,2,1),low,high,(k,2*k+1,k+2),strict=True)):
        q,t=divmod(hi,m*k)
        z=lo+k*t+carry
        c,word=divmod(z,r)
        assert q<=r-k-1 and c<cap and z<4*r*k and word<r
        assert lo+k*hi+carry==word+(q*m+c)*r
        carry=q*m+c
        assert carry<=(r-2,2*r-2,r-1)[i]
        over|=carry>=r
        digits.append(word)
    digits.append(carry)
    assert sum(v*r**i for i,v in enumerate(digits))==x*y
    return "two_word_carry" if over else "small"


def receipt():
    reduced=Counter(simulate(4,x,y) for x in range(256) for y in range(256))
    full=Counter(simulate(K,x,y) for _,items in products() for x,y in items)
    protocol=Counter(simulate(K,x,y) for _,x,y,d,_,_ in quotes() if d)
    assert sum(reduced.values())==65536 and sum(full.values())==496 and sum(protocol.values())==48
    assert all(c["two_word_carry"] and c["small"] for c in (reduced,full,protocol))
    return dict(reduced=reduced,full=full,protocol=protocol,proof=theorem(),
                sources={p:digest(HERE/p) for p in (*FILES,"fixtures.py","models.py","controls.cairo")})


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data=receipt()
    if sys.argv[1:]:
        [path]=sys.argv[1:]
        with Path(path).open("x") as out:
            json.dump(data,out,indent=2,sort_keys=True)
            out.write("\n")
    else:
        assert data==json.loads((HERE/"models.json").read_text())
    for name in ("reduced","full","protocol"):
        print(name,data[name])
