"""Review post-guard simplification and the repeated controls."""
from pathlib import Path
from collections import Counter
import json
import subprocess
import sys


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,verify
sys.path.insert(0,str(HERE.parent/'uporder'))
import corelib as core

PINS=["4c02e13a8e3e4e784dbc555b6646dffab5b1f04a","c7ec31b1e335a487c3e5d1d0c209bb57160cebaf"]
SUITES={"":("guardtails/fixtures.py",368),"plus":("translated/unsigned.py",1430),"minus":("translated/signed.py",1437),"meet":("ordermeet/fixtures.py",1927),"earlier":("orderjoins/fixtures.py",1610),"plain":("order/fixtures.py",1112),"drift":("drift/fixtures.py",579),"app":("language/examples.py",146),
    "residual":("residual/fixtures.py",618),"linear":("relation/fixtures.py",564),
    "end":("endpoint/fixtures.py",362),"product":("linearmul/fixtures.py",535),
    "signed":("signed/fixtures.py",318),"unsigned":("relations/fixtures.py",45),
    "params":("signedparams/regions.py",262),"tail":("signedtail/fixtures.py",352),
    "joins":("signedjoins/fixtures.py",185),"converted":("converted/fixtures.py",420)}


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def review():
    if not __debug__:
        raise ValueError("Enable assertions")
    proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Tail.lean"],text=True)
    assert "sorryAx" not in proof and all("GuardTail."+n in proof for n in ("known","inverted","effects"))
    ref=read("one")
    machine,pins=ref["machine"],ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==PINS
    aa=read("control")
    assert aa["machine"]==machine and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    targets=[]
    for name,(source,count) in SUITES.items():
        data,delta=suite(HERE,name,source,count,pins,machine)
        if name:
            old=read("../translated/"+name+"-one")
            assert data["samples"][0]["vm"]==old["samples"][1]["vm"]
            assert pins["A"]==old["revisions"]["B"]
        if name in ("plus","minus"):
            targets.extend(delta)
        elif not name:
            assert not delta
    assert sum(k=="gas" and y<x for _,k,x,y in targets)==220
    assert sum(k=="steps" and y<x for _,k,x,y in targets)==40
    assert all(k=="holes" and y==x+1 for _,k,x,y in targets if y>x)
    assert sum(k=="holes" and y>x for _,k,x,y in targets)==10
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))
    for mode in ("prove","check"):
        subprocess.run([sys.executable,HERE/"replay.py",mode],check=True)


if __name__=="__main__":
    review()
