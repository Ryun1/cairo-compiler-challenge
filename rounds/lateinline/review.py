"""Replay typed helpers at the arithmetic, contract and caller boundaries."""
from collections import Counter
from contextlib import chdir
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
import contracts
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,verify

EARLY="af2058f56c179ff71c60c061ea736c0134499f9f"
NEW="4f3c798bef2334b0ac4aa55304fb4784889fb63e"
PROBES={"":("lateinline/work.py",991),"app":("language/examples.py",146),
    "params":("signedparams/regions.py",262),"returns":("signedreturn/fixtures.py",294),
    "product":("linearmul/fixtures.py",535),"residual":("residual/fixtures.py",618),
    "wide":("wideproduct/fixtures.py",221),"drift":("drift/fixtures.py",579),
    "mul":("signedmul/fixtures.py",287),"unsigned":("relations/fixtures.py",45),
    "decode":("serde/cases.py",104),"signed":("relation/fixtures.py",564)}


def read(root,n):
    return json.loads((root/(n+".json")).read_text())


def review(root,versions,only=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    dirs=[HERE/"Block.lean"]
    lemmas=["Late.simulate","Late.splice"]
    if root!=HERE:
        dirs.append(root/"Local.lean")
        lemmas+=["Exact.dead","Exact.reuse","Exact.carry"]
    p=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,
            input="\n".join(f.read_text() for f in dirs))
    assert "sorryAx" not in p and all(k in p for k in lemmas)
    group=read(root,"classes")
    contracts.review(group,versions)
    one=read(root,"one")
    pins,machine=one["revisions"],one["machine"]
    assert group["machine"]==machine
    for arm,key in zip("AB",versions):
        assert all(group["revisions"][key][k]==v for k,v in pins[arm].items())
    aa=read(root,"control")
    assert aa["machine"]==machine and aa["source"]==one["source"]
    assert aa["samples"][0]==one["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    if only:
        return
    out={}
    for tag,(src,count) in PROBES.items():
        with chdir((HERE.parent/src).parent):
            data,changes=suite(root,tag,src,count,pins,machine)
        out[tag]=changes
    lib=read(root,"core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    out["core"]=core.review(lib)
    print("core",Counter((k,y>x) for _,k,x,y in out["core"]))
    return out


if __name__=="__main__":
    changes=review(HERE,{"certified":EARLY,"lateinline":NEW},"--contracts" in sys.argv)
    if changes:
        deltas=changes[""]
        assert sum(k=="steps" for n,k,x,y in deltas)==198
        assert all(y<x and ("_default_" in n or "::account_" in n) for n,k,x,y in deltas)
        assert ("cases::cases::account_256","steps",17194,14378) in deltas
