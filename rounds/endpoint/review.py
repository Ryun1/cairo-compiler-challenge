"""Replay checked sums with a single exceptional value, application and class controls."""
import json
from pathlib import Path
import runpy
import subprocess
import footprint

HERE=Path(__file__).resolve().parent

def review():
    verify=runpy.run_path(str(HERE.parent/"relation/review.py"))["verify_all"]
    changes=verify(HERE,*footprint.PINS.values(),"endpoint/fixtures.py",362,
        extras=("signedmul/Product.lean","linearmul/Atoms.lean"),more={"linear":("relation/fixtures.py",564),
        "product":("linearmul/fixtures.py",535),"mul":("signedmul/fixtures.py",287)})
    classes=json.loads((HERE/"classes.json").read_text())
    footprint.review(classes)
    ref=json.loads((HERE/"one.json").read_text())
    assert ref["machine"]==classes["machine"]
    for key,arm in zip(footprint.PINS,"AB"):
        assert all(classes["revisions"][key][k]==v for k,v in ref["revisions"][arm].items())
    proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Endpoint.lean"],text=True)
    assert "sorryAx" not in proof and all(f"Exclude.{k}" in proof for k in ("whole","outside"))
    for name,field,before,after in changes[""]:
        assert not any(k in name for k in ("_p1_","_p2_","_n2_","t_both_"))
        assert after<before
    assert sum(f=="gas" for _,f,_,_ in changes[""])==116
    assert ("cases::cases::batch_256","steps",18909,17813) in changes[""]
    assert ("cases::cases::batch_256","gas",2040380,1817660) in changes[""]
    return changes


if __name__=="__main__":
    changes=review()
    assert all(y<x for rows in changes.values() for _,_,x,y in rows)
    assert {k for k,v in changes.items() if v}=={"","params","linear","mul","product","core"}
    assert {n.rsplit("::",1)[1] for n,*_ in changes["core"]}=={"test_inv_mod_negatives","test_egcd_neg"}
