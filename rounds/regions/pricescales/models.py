"""Prove fixed scales and instantiate every dynamic pair precision."""
from collections import Counter
import hashlib
import json
from math import isqrt
from pathlib import Path
import subprocess
import sys
import tempfile

from fixtures import HERE,P,R,K,DIVISORS,VARIANTS,vectors
from narrow_pairs import WIDTHS
from measure import digest

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean",
       "../commission/Ratio.lean","../weighted/Weighted.lean","../linerates/Context.lean",
       "../fullratio/Digits.lean","Scale.lean")


def precision(a,b):
    n=(2**a-1)*(2**b-1)
    root=(n+1)*R>=P
    cap=isqrt(n)+1 if root else n+1
    return n,cap,root


def verify():
    body="\n".join((HERE/f).read_text().removeprefix("import Std\n") for f in FILES)
    text="import Std\n"+body
    caps={}
    for a in WIDTHS:
        for b in WIDTHS:
            n,cap,root=precision(a,b)
            caps[f"{a}_{b}"]=[n,cap,root]
            text+=f"""
example (x y d : Nat) (hx : x<2^{a}) (hy : y<2^{b}) (hd : d<2^128)
    (out : Inline.Output) :
    Scale.pair x y d {cap} {str(root).lower()} out ↔ out=Ratio.source x y d false := by
  have bound := Nat.mul_le_mul (show x≤2^{a}-1 by omega) (show y≤2^{b}-1 by omega)
  exact Scale.pair_exact _ _ _ {n} _ _ bound (by decide +kernel) hd
         (by decide +kernel) (by decide +kernel) out
"""
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"Model.lean"
        path.write_text(text)
        proof=subprocess.run(["lean","-j1","-M1600","-DwarningAsError=true",path],
                    text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        if proof.returncode or "sorryAx" in proof.stdout or "Scale.maximum" not in proof.stdout:
            raise ValueError(proof.stdout[-2800:])
    return dict(source=hashlib.sha256(text.encode()).hexdigest(),axioms=proof.stdout,caps=caps,
                lean=subprocess.check_output(["lean","--version"],text=True).strip())


def simulate(k,r,x,y,d,m,up):
    assert 0<=x<r and 0<=y<=m<r and 1<d<r and k*k==r
    correction=d-1 if up else 0
    actual=x*y+correction
    expected=actual//d
    if m<k:
        top=(r-1)*m+correction
        assert actual<=top<r*k
        if top//d<r:
            path="single"
            z=actual//d
        else:
            assert d<k
            high,rem=divmod(actual,d*k)
            assert high<r and rem//d<k
            if high>=k:
                assert expected>=r
                return "coarse_over"
            z=high*k+rem//d
            path="coarse_ok"
    else:
        assert not up
        hi,lo=divmod(x,k)
        carry,b=divmod(lo*y,k)
        a=hi*y+carry
        assert a*k+b==x*y and a<=k*r-2*k
        if d<k and a>=r:
            assert expected>=r
            return "early"
        q,s=divmod(a,d)
        t=(s*k+b)//d
        assert q<r and t<k
        z=q*k+t
        path=("short" if d<k else "long")+("_ok" if z<r else "_over")
        cap=(r-1 if d<k else k*r-2*k)//d*k+(d*k-1)//d
        assert z<=cap
        if cap<r:
            path="upcast"
    assert z==expected
    return path


def receipt():
    finite=Counter(simulate(8,64,x,y,d,m,up)
                   for d in range(2,64) for x in range(64)
                   for m,up in ((63,False),(7,False),(7,True)) for y in range(m+1))
    arch=Counter(simulate(K,R,x,y,d,2**width-1,name=="up")
                 for name,width in VARIANTS.items() for d in DIVISORS
                 for _,examples in vectors(d,width,name=="up") for x,y,_ in examples)
    assert sum(arch.values())==768 and arch.keys()==finite.keys()
    return dict(sources={f:digest(HERE/f) for f in (*FILES,"models.py","fixtures.py","narrow_pairs.py")},
                proof=verify(),finite=finite,full=arch)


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
