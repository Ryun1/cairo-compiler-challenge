"""Review transitive order eliminations and its whole contract with all receipts."""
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

PINS=["16cd0d6e568ca5f4fca6442813e1cf7173016d7b","72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3"]
SUITES={"":("orderjoins/fixtures.py",1610),"plain":("order/fixtures.py",1112),"drift":("drift/fixtures.py",579),"app":("language/examples.py",146),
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
    src=(HERE.parent/"order/Order.lean").read_text() + "\n" + (HERE/"Join.lean").read_text()
    proof=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,input=src)
    assert "sorryAx" not in proof and all("OrderGuard."+n in proof for n in ("sound","strict","weak","ties","unsigned"))
    assert all("OrderJoin."+n in proof for n in ("merge","sound","subtract","less","ties"))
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
    app=read("compile")
    assert app["machine"]==machine
    for k in "AB":
        assert all(app["pins"][k][f]==v for f,v in pins[k].items() if f!="binary")
    subprocess.run([sys.executable,HERE/"compile.py"],check=True)
    return pins,machine


def review():
    pins,machine=proof_and_contract()
    for name,(source,count) in SUITES.items():
        data,delta=suite(HERE,name,source,count,pins,machine)
        if not name:
            row="cases::cases::invoice_256"
            for field,x,y in [("steps",12586,10282),("builtin.range_check_builtin",1793,1025),("gas",1386790,1102630)]:
                assert (row,field,x,y) in delta
            assert sum(k=="gas" and y<x for _,k,x,y in delta)==937
            assert not any(y>x for n,k,x,y in delta)
        else:
            old=read("../uporder/"+(name+"-" if name!="plain" else "")+"one")
            assert data["samples"][0]["vm"]==old["samples"][1]["vm"]
            assert pins["A"]==old["revisions"]["B"]
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--dispatch" in sys.argv:
        proof_and_contract()
    else:
        review()
