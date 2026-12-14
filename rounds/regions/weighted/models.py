"""Kernel-check the dynamic plan and replay every 8-bit-model input."""
import hashlib
from math import isqrt
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from fixtures import CASES, HERE, R, K
from measure import digest

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean",
       "../commission/Ratio.lean","Weighted.lean")
PRIME=2**251+17*2**192+1


def bound(maximum):
    # KnownSmallQuotient is attempted before KnownSmallLhs.
    a=(R-1)*maximum
    q=a//K+1
    if q*R<PRIME:
        return q,False
    return isqrt(a)+1,True


def instantiate(maximum):
    cap,root=bound(maximum)
    return f"""
example (x y d : Nat) (hx : x < 2^128) (hy : y ≤ {maximum}) (hd : d < 2^128)
    (out : Option (Option Nat)) :
    runtime x y d {cap} {str(root).lower()} out ↔ out = Ratio.source x y d false := by
  apply Weighted.exact _ _ _ _ _ hx (by omega) hd
  intro high
  apply Weighted.specializes _ _ _ {maximum} _ _ hx hy high
  unfold criteria
  decide +kernel
"""


def verify():
    head="\n".join((HERE/f).read_text().removeprefix("import Std\n") for f in FILES)
    maxima={k or 2**w-1 for w,k in CASES.values()}|{2_500_000_000}
    text="import Std\n"+head+"\nopen Weighted\n"+"".join(instantiate(n) for n in sorted(maxima))
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"Model.lean"
        path.write_text(text)
        proof=subprocess.run(["lean","-j1","-M1500","-DwarningAsError=true",path],
                    text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        if proof.returncode or "sorryAx" in proof.stdout or "Weighted.exact" not in proof.stdout:
            raise ValueError(proof.stdout[-2800:])
    return dict(source=hashlib.sha256(text.encode()).hexdigest(),axioms=proof.stdout,
                caps={str(n):list(bound(n)) for n in sorted(maxima)},
                lean=subprocess.check_output(["lean","--version"],text=True).strip())


def finite():
    counts=dict(zero=0,overflow=0,small=0,large=0)
    for x in range(256):
        for y in range(16):
            for d in range(256):
                if d==0:
                    counts["zero"]+=1
                    continue
                expected=x*y//d
                if d<16:
                    q,r=divmod(x,d)
                    extra=r*y//d
                    assert r*y<256 and extra<256
                    z=q*y+extra
                    assert z<4096
                    counts["overflow" if z>=256 else "small"]+=1
                else:
                    z=x*y//d
                    assert z<256
                    counts["large"]+=1
                assert z==expected
    assert sum(counts.values())==2**20
    return counts


def receipt():
    return dict(sources={f:digest(HERE/f) for f in (*FILES,"models.py","fixtures.py")},
                proof=verify(),finite=finite())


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
    print(data["finite"],data["proof"]["caps"])
