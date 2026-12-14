"""Review the normalized subtotal and its whole contract with all receipts."""
from pathlib import Path
from collections import Counter
import json
import subprocess
import sys
import contract

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,verify

PINS=["e1f000cd8b1596549363ee538b703059bd1eb65e","f5e8d02bf615d7dbdc5b911b15cce22f0c5cb2cf"]
SUITES={"":("rebalance/fixtures.py",1159),"mixed":("crest/fixtures.py",1551),"signedspine":("envelope/fixtures.py",1066),"drift":("drift/fixtures.py",579),"app":("language/examples.py",146),
    "residual":("residual/fixtures.py",618),"linear":("relation/fixtures.py",564),
    "end":("endpoint/fixtures.py",362),"product":("linearmul/fixtures.py",535),
    "signed":("signed/fixtures.py",318),"unsigned":("relations/fixtures.py",45),
    "params":("signedparams/regions.py",262),"tail":("signedtail/fixtures.py",352),
    "joins":("signedjoins/fixtures.py",185),"converted":("converted/fixtures.py",420)}


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def proof_and_contract():
    if not __debug__:
        raise ValueError("Enable assertions")
    src="\n".join((HERE.parent/n).read_text() for n in ("signed/Signed.lean","drift/Drift.lean","envelope/Envelope.lean","crest/Crest.lean","rebalance/Normalize.lean"))
    proof=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,input=src)
    assert "sorryAx" not in proof and all("Crest."+n in proof for n in ("endpoints","cannotFail","fuse","compose"))
    assert all("Normalize."+n in proof for n in ("addTerm","accumulated","groupedValue","normalize","check"))
    dispatch=read("dispatch")
    contract.review(dispatch)
    ref=read("one")
    machine,pins=ref["machine"],ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==PINS
    assert dispatch["machine"]==machine
    for arm in "AB":
        assert all(dispatch["revisions"][arm][k]==v for k,v in pins[arm].items())
    aa=read("control")
    assert aa["machine"]==machine and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    return pins,machine


def review():
    pins,machine=proof_and_contract()
    for name,(source,count) in SUITES.items():
        data,delta=suite(HERE,name,source,count,pins,machine)
        if not name:
            row="cases::cases::meter_256"
            for field,x,y in [("steps",16426,14634),("gas",2208330,2029130)]:
                assert (row,field,x,y) in delta
            assert sum(k=="gas" and y<x for _,k,x,y in delta)==1062
            assert not any(y>x for _,k,x,y in delta)
        if name=="mixed":
            assert ("cases::cases::billing_256","steps",7979,7211) in delta
            assert not any(y>x for _,k,x,y in delta)
            old=read("../crest/one")
            assert old["revisions"]["B"]==pins["A"]
            assert old["samples"][1]["vm"]==data["samples"][0]["vm"]
            from measure import diff
            changes=list(diff(old["samples"][0]["vm"],data["samples"][1]["vm"]))
            print("both",Counter((k,y>x) for _,k,x,y in changes))
            faults={n for n,k,x,y in verify(old) if y>x}
            print("earlier losses",len(faults),sum(n in faults and y>x for n,k,x,y in changes))
            assert len(faults)==91
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--dispatch" in sys.argv:
        proof_and_contract()
    else:
        review()
