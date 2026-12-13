"""Signed comparisons. Rebuild all generated cases, recheck the Lean mathematics."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import core
from measure import verify

COMMERCIAL="dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91"
SIGNED="50cf47d0d31d64ff3283dbb06cdf17e0cd182866"
JOIN="96339fde88c6ddbfce0eeec9965bb83935c151fb"


def review(joins=False):
    if not __debug__:
        raise ValueError("Enable assertions")
    root=HERE.parent/"signedjoins" if joins else HERE
    lean=[HERE/"Signed.lean"]
    if joins:
        lean.append(root/"Joins.lean")
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/"Proof.lean"
        p.write_text("\n".join(f.read_text() for f in lean))
        out=subprocess.check_output(["lean","-DwarningAsError=true",p],text=True)
        assert "sorryAx" not in out and "Signed.step" in out
        if joins:
            assert "Signed.cover" in out
        print(out.strip())
    def load(name):
        return json.loads((root/(name+".json")).read_text())
    captured=load("one")
    refs=captured["revisions"]
    assert [refs[k]["commit"] for k in "AB"]==([SIGNED,JOIN] if joins else [COMMERCIAL,SIGNED])
    aa=load("control")
    assert aa["machine"]==captured["machine"] and aa["source"]==captured["source"]
    assert aa["samples"][0]==captured["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==refs["A"]
    def suite(prefix,path,n):
        trial=load(prefix+"one")
        assert trial==load(prefix+"two") and trial["revisions"]==refs
        assert trial["machine"]==captured["machine"] and len(trial["samples"][0]["vm"])==n
        source=subprocess.check_output([sys.executable,"-c",
            "import runpy,sys;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",path])
        assert trial["source"]==hashlib.sha256(source).hexdigest()
        delta=verify(trial)
        print(prefix,Counter((k,y>x) for _,k,x,y in delta))
        print("increases",[row for row in delta if row[3]>row[2]][:10])
        return delta
    changes=suite("",root/"fixtures.py",185 if joins else 318)
    if joins:
        assert ("cases::cases::batch_96_2","steps",3881,3496) in changes
        more=suite("signed-",HERE/"fixtures.py",318)
        assert all("::branch_" in n for n,k,x,y in more)
    else:
        assert ("cases::cases::reconcile_96","steps",4643,3202) in changes
        assert all(y<x for _,_,x,y in changes)
        assert len([1 for _,k,x,y in changes if k=="steps"])==317
    assert not suite("app-",HERE.parent/"language/examples.py",146)
    lib=load("core")
    assert lib["revisions"]==refs and lib["machine"]==captured["machine"]
    assert not core.review(lib)


if __name__=="__main__":
    review("--joins" in sys.argv)
