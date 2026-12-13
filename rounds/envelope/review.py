"""Review the signed prefix region and its whole contract with all receipts."""
from pathlib import Path
from collections import Counter
import json
import subprocess
import sys
import contract

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,verify

PINS=["af2058f56c179ff71c60c061ea736c0134499f9f","b1225347895b106c6d332ff5c2106d363cddc665"]
SUITES={"":("envelope/fixtures.py",1066),"drift":("drift/fixtures.py",579),"app":("language/examples.py",146),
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
    src="\n".join((HERE.parent/n).read_text() for n in ("signed/Signed.lean","drift/Drift.lean","envelope/Envelope.lean"))
    proof=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,input=src)
    assert "sorryAx" not in proof and all("Envelope."+n in proof for n in ("fuse","scans","regroup","scale"))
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
            assert ("cases::cases::payroll_256","steps",21547,12331) in delta
            assert ("cases::cases::payroll_256","builtin.range_check_builtin",3073,769) in delta
            assert ("cases::cases::payroll_256","gas",2881710,1798830) in delta
            assert sum(k=="gas" and y<x for _,k,x,y in delta)==713
            assert all(y<x for _,k,x,y in delta)
            for name,k,x,y in delta:
                if k=="builtin.range_check_builtin":
                    assert not any(tag in name for tag in ["_early_","_late_","_separate_","_canceled_"])
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--dispatch" in sys.argv:
        proof_and_contract()
    else:
        review()
