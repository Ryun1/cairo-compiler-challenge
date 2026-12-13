"""Verify release arithmetic counters, source digests, observed failures and Lean models."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,verify

BASE="0c9651fc5b59338e9d7e27d596af300d53fe5080"
NEW="3bbc7bd241b0b0c60021b5b4139ba4558a79503f"
CONTROL={
    "unsigned":("relations/fixtures.py",45),
    "app":("language/examples.py",146),
    "params":("signedparams/regions.py",262),
    "tail":("signedtail/fixtures.py",352),
    "returns":("signedreturn/fixtures.py",294),
    "signed":("signed/fixtures.py",318),
    "joins":("signedjoins/fixtures.py",185),
    "wide":("wideproduct/fixtures.py",221),
}


def verify_all(root,base,new,main_source,count,extras=(),more=None):
    if not __debug__:
        raise ValueError("Enable assertions")
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"Proof.lean"
        files=["signed/Signed.lean","relations/Relations.lean","relation/Linear.lean",*extras]
        src.write_text("\n".join((root.parent/f).read_text() for f in files))
        proof=subprocess.check_output(["lean","-DwarningAsError=true",src],text=True)
        assert "sorryAx" not in proof and "Linear.preserve" in proof
        if extras:
            assert "Products.substitute" in proof
        print(proof.splitlines()[-1])
    def read(n):
        return json.loads((root/(n+".json")).read_text())
    ref=read("one")
    m,p=ref["machine"],ref["revisions"]
    assert [p[arm]["commit"] for arm in "AB"]==[base,new]
    aa=read("control")
    assert aa["machine"]==m and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==p["A"]
    pairs={"":(main_source,count),**CONTROL,**(more or {})}
    changes={name:suite(root,name,src,n,p,m)[1] for name,(src,n) in pairs.items()}
    lib=read("core")
    assert lib["machine"]==m and lib["revisions"]==p
    changes["core"]=core.review(lib)
    print("core",Counter((f,y>x) for _,f,x,y in changes["core"]))
    return changes


def main():
    changes=verify_all(HERE,BASE,NEW,"relation/fixtures.py",564)
    assert {name for name,rows in changes.items() if rows}=={"","params","joins"}
    assert all(b<a for rows in changes.values() for _,_,a,b in rows)
    assert ("cases::cases::ledger_256","steps",11815,10791) in changes[""]
    assert not any(any(k in n for k in ("::negative_","::distinct_","::half_i128_")) for n,*_ in changes[""])


if __name__=="__main__":
    main()
