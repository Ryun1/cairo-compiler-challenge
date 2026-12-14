"""Verify loop evidence across signed and unsigned totals, effects and dispatch."""
from collections import Counter
from contextlib import chdir
from pathlib import Path
import json
import subprocess
import sys

import contract

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,verify,core

PINS=["482fea4d1d22856919776b4846aa75bc0b1a82f9","eeba8580cb17838990a788393f29deb5fb2f81d8"]
SUITES={"indexed":("regions/indexsum/fixtures.py",101),"multi":("regions/multitotal/fixtures.py",70),
        "effects":("regions/multitotal/effects.py",14),"totals":("regions/signedtotals/fixtures.py",119),
        "filter":("regions/filterpath/fixtures.py",200),"fences":("regions/filterpath/effects.py",13),
        "tail":("signedtail/fixtures.py",352),"app":("language/examples.py",146)}


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def proof():
    src="\n".join((HERE.parent/(p+".lean")).read_text() for p in
                   ("signed/Signed","charges/Charges","charges/Monotone"))
    out=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],input=src,text=True)
    assert "sorryAx" not in out
    assert all("Charges."+k in out for k in ("budget","one","many","simulate","fusion","shrink","bounded"))


def review():
    if not __debug__:
        raise ValueError("Enable assertions")
    proof()
    first=read("one")
    pins,machine=first["revisions"],first["machine"]
    assert [pins[k]["commit"] for k in "AB"]==PINS
    aa=read("control")
    assert aa["machine"]==machine and aa["source"]==first["source"]
    assert aa["samples"][0]==first["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    dispatch=read("dispatch")
    contract.review(dispatch)
    assert dispatch["machine"]==machine
    for k in "AB":
        assert all(dispatch["revisions"][k][f]==v for f,v in pins[k].items())
    if "--dispatch" in sys.argv:
        return
    _,delta=suite(HERE,"","charges/fixtures.py",133,pins,machine)
    assert all(n.endswith("_1") for n,k,x,y in delta if y>x)
    for f in ("steps","gas","builtin.range_check_builtin"):
        assert sum(k==f and y<x for n,k,x,y in delta)==50
        assert sum(k==f and y>x for n,k,x,y in delta)==4
    assert ("cases::cases::t_net_256","steps",11172,6591) in delta
    for n,(src,count) in SUITES.items():
        with chdir((HERE.parent/src).parent):
            data,d=suite(HERE,n,src,count,pins,machine)
        old=read("../meridian/"+n+"-one")
        assert old["source"]==data["source"] and old["revisions"]["B"]==pins["A"]
        assert old["samples"][1]["vm"]==data["samples"][0]["vm"]
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    review()
