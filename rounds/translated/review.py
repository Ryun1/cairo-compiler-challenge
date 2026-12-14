"""Review integer translation and cancellation and its whole contract with all receipts."""
from pathlib import Path
from collections import Counter
import json
import subprocess
import sys
import contract

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,verify
sys.path.insert(0,str(HERE.parent/'uporder'))
import corelib as core

PINS=["172685f8e95b18e93fcb2f56ea1741b6d0eaebe6","4c02e13a8e3e4e784dbc555b6646dffab5b1f04a"]
SUITES={"plus":("translated/unsigned.py",1430),"minus":("translated/signed.py",1437),"meet":("ordermeet/fixtures.py",1927),"earlier":("orderjoins/fixtures.py",1610),"plain":("order/fixtures.py",1112),"drift":("drift/fixtures.py",579),"app":("language/examples.py",146),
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
    src=(HERE.parent/"order/Order.lean").read_text() + "\n" + (HERE.parent/"orderjoins/Join.lean").read_text() + "\n" + (HERE.parent/"ordermeet/Select.lean").read_text() + "\n" + (HERE/"Translate.lean").read_text()
    proof=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,input=src)
    assert "sorryAx" not in proof and all("OrderGuard."+n in proof for n in ("sound","strict","weak","ties","unsigned"))
    assert all("OrderJoin."+n in proof for n in ("merge","sound","subtract","less","ties"))
    assert all("CombinedOrder."+n in proof for n in ("prefer","selected"))
    assert all("Translated."+n in proof for n in ("product","swap","commonLeft","commonRight","preserve"))
    dispatch=read("dispatch")
    contract.review(dispatch)
    ref=read("plus-one")
    machine,pins=ref["machine"],ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==PINS
    assert dispatch["machine"]==machine
    for arm in "AB":
        assert all(dispatch["revisions"][arm][k]==v for k,v in pins[arm].items())
    for name,group in (("unsigned","plus"),("signed","minus")):
        ref=read(group+"-one")
        aa=read(name+"-control")
        assert aa["machine"]==machine and aa["source"]==ref["source"]
        assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
        assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    return pins,machine


def review():
    pins,machine=proof_and_contract()
    app=read("compile")
    assert app["machine"]==machine
    for k in "AB":
        assert all(app["pins"][k][f]==v for f,v in pins[k].items() if f!="binary")
    subprocess.run([sys.executable,HERE/"compile.py"],check=True)
    targets=[]
    for name,(source,count) in SUITES.items():
        data,delta=suite(HERE,name,source,count,pins,machine)
        if name in ("plus","minus"):
            targets.extend(delta)
        else:
            old=read("../ordermeet/"+(name+"-" if name!="meet" else "")+"one")
            assert data["samples"][0]["vm"]==old["samples"][1]["vm"]
            assert pins["A"]==old["revisions"]["B"]
    row="cases::cases::windows_256"
    for field,x,y in [("steps",12593,11825),("gas",1384710,1289990),("builtin.range_check_builtin",1793,1537)]:
        assert (row,field,x,y) in targets
    assert sum(k=="gas" and y<x for _,k,x,y in targets)==1854
    assert not any(k=="gas" and y>x for n,k,x,y in targets)
    assert sum(k=="steps" and y>x for _,k,x,y in targets)==75
    assert all("test_reverse_" in n and y==x+1 for n,k,x,y in targets if k=="steps" and y>x)
    assert sum(k=="holes" and y>x for _,k,x,y in targets)==170
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--dispatch" in sys.argv:
        proof_and_contract()
    else:
        review()
