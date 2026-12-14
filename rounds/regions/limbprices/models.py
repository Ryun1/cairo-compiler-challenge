"""Independently check the field bound and arbitrary split witnesses."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from fixtures import CASES, HERE, R
from measure import digest

FILES=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
       "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean","Limbs.lean")


def proof():
    head="import Std\n"+"\n".join((HERE/f).read_text().removeprefix("import Std\n") for f in FILES)
    claims=[]
    for name,(width,k) in CASES.items():
        maximum=k or 2**width-1
        if name in ("wrap","over"):
            claims.append(f"example : 2^251 ≤ (2^128-1)*{maximum} := by decide +kernel")
        else:
            claims.append(f"""example (x y : Nat) (hx : x < 2^128) (hy : y ≤ {maximum}) (hi lo : Nat) :
  Word.LowSplit (x*y%Region.P) hi lo ↔ hi = (x*y)/Region.R ∧ lo = (x*y)%Region.R :=
  Limbs.exact ⟨x,y,2^128-1,{maximum},by omega,hy,by decide +kernel⟩ hi lo""")
    text=head+"\n"+"\n".join(claims)
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"Check.lean"
        path.write_text(text)
        run=subprocess.run(["lean","-j1","-M1500","-DwarningAsError=true",path],
                           text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        if run.returncode or "sorryAx" in run.stdout or "Limbs.sequence" not in run.stdout:
            raise ValueError(run.stdout[-2048:])
    return dict(source=hashlib.sha256(text.encode()).hexdigest(),axioms=run.stdout,
                lean=subprocess.check_output(["lean","--version"],text=True).strip())


def reduced():
    # Prime P = H*R+1, 4-bit words, 7-bit strict product bound.
    r,p,h=16,193,12
    checked=accepted=aliases=0
    for x in range(r):
        for y in range(r):
            field=x*y%p
            legal=[]
            for hi in range(r):
                for lo in range(r):
                    checked+=1
                    narrow=hi==0 and lo==field and field<r
                    extra=(lo+r-1 if hi==h else hi+r-h)%p
                    wide=hi!=0 and extra<r and (hi*r+lo)%p==field
                    if narrow or wide:
                        legal.append((hi,lo))
            assert legal==[divmod(field,r)]
            if x*y<128:
                accepted+=1
                assert legal==[divmod(x*y,r)]
            elif legal!=[divmod(x*y,r)]:
                aliases+=1
    assert checked==65536 and accepted and aliases
    return dict(witnesses=checked,under_cap=accepted,excluded_aliases=aliases)


def receipt():
    return dict(proof=proof(),reduced=reduced(),
                sources={f:digest(HERE/f) for f in (*FILES,"fixtures.py","models.py")})


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    data=receipt()
    if sys.argv[1:]:
        [dest]=sys.argv[1:]
        with Path(dest).open("x") as out:
            json.dump(data,out,indent=2,sort_keys=True)
            out.write("\n")
    else:
        assert data==json.loads((HERE/"models.json").read_text())
    print(data["reduced"])
