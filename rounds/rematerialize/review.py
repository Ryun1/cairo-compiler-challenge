"""Replay fixed source generators, resource comparisons, proof and controls."""
from pathlib import Path
from contextlib import chdir
from collections import Counter
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import proof, core, suite, verify

SUITES={
    "": ("rematerialize/fixtures.py",120),
    "scale": ("rematerialize/scaling.py",4),
    "nearby": ("rematerialize/nearby.py",100),
    "siblings": ("loopfamily/fixtures.py",231),
    "cursor": ("rangecursor/fixtures.py",204),
    "ranges": ("rangefor/fixtures.py",249),
    "factors": ("weights/fixtures.py",187),
    "chain": ("charges/fixtures.py",133),
    "indexed": ("regions/indexsum/fixtures.py",101),
    "app": ("language/examples.py",146),
}


def read(key):
    return json.loads((HERE/(key+".json")).read_text())


def main():
    proof(["rematerialize/Materialize"],["Materialize."+s for s in (
        "restore","agree","edge","no_rebuild","repeated")])
    ref=read("one")
    pins,machine=ref["revisions"],ref["machine"]
    assert [pins[k]["commit"] for k in "AB"] == [
        "077c9d25b74e223da48ee043f0045641bb8dd9e6", "56f4b467c8125ef2e846150c0d0f22482a78f784"]
    aa=read("control")
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    assert aa["machine"]==machine and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    for name,(script,n) in SUITES.items():
        with chdir((HERE.parent/script).parent):
            data,delta=suite(HERE,name,script,n,pins,machine)
        if name not in ("","siblings","scale","nearby"):
            old=read("../zenith/"+name+"-one")
            assert data["source"]==old["source"] and old["revisions"]["B"]==pins["A"]
            assert data["samples"][0]["vm"]==old["samples"][1]["vm"]
        if name in ("","scale"):
            for item in delta:
                if item[1]=="steps" and item[0].endswith(("_512","_1536","_1024")):
                    print(item)
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    main()
