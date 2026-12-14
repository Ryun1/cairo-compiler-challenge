"""Replay fixed source generators, resource comparisons, proof and controls."""
from pathlib import Path
from contextlib import chdir
from collections import Counter
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import proof, core, suite, verify

AFTER="97b23ccf0d2e194fb9db4015ea9f6df60b5d02b7"
SUITES={"":("balanceplan/fixtures.py",405),"sums":("regions/wide/fixtures.py",82),
        "cuts":("regions/wide/partitions.py",41),"chain":("charges/fixtures.py",133),
        "mixed":("crest/fixtures.py",1551),"app":("language/examples.py",146)}


def check(path=HERE,commit=AFTER):
    proof(["sumproof/Casts","differencecheck/Encoding","balanceplan/Debits"],
          ["Balance."+x for x in ("exact","prefixes","limit","difference")])
    def read(name):
        return json.loads((path/(name+".json")).read_text())
    ref=read("one")
    pins,machine=ref["revisions"],ref["machine"]
    assert [pins[k]["commit"] for k in "AB"]==["077c9d25b74e223da48ee043f0045641bb8dd9e6",commit]
    aa=read("control")
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    assert aa["machine"]==machine and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    for name,(script,n) in SUITES.items():
        with chdir((HERE.parent/script).parent):
            data,delta=suite(path,name,script,n,pins,machine)
        if name in ("chain","mixed","app"):
            old=read("../zenith/"+name+"-one")
            assert data["source"]==old["source"] and old["revisions"]["B"]==pins["A"]
            assert data["samples"][0]["vm"]==old["samples"][1]["vm"]
        if path!=HERE:
            prior=read("../balanceplan/"+(name+"-" if name else "")+"one")
            assert data["samples"][0]==prior["samples"][0] and data["source"]==prior["source"]
            if not name:
                assert prior["revisions"]["B"]["commit"]==AFTER
                mid=dict(A=prior["revisions"]["B"],B=pins["B"])
                extra,changes=suite(path,"first",script,n,mid,machine)
                assert extra["samples"][0]["vm"]==prior["samples"][1]["vm"]
                assert extra["samples"][1]==data["samples"][1]
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    check()
