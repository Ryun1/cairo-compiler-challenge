"""Replay typed product semantics and signed application, region and ABI controls."""
import json
from pathlib import Path
import runpy
import deployed

HERE=Path(__file__).resolve().parent

def review():
    verify=runpy.run_path(str(HERE.parent/"relation/review.py"))["verify_all"]
    changes=verify(HERE,*deployed.PINS.values(),"linearmul/fixtures.py",535,
        extras=("signedmul/Product.lean","linearmul/Atoms.lean"),more={"linear":("relation/fixtures.py",564)})
    classes=json.loads((HERE/"classes.json").read_text())
    deployed.review(classes)
    ref=json.loads((HERE/"one.json").read_text())
    assert ref["machine"]==classes["machine"]
    for key,arm in zip(deployed.PINS,"AB"):
        assert all(classes["revisions"][key][k]==v for k,v in ref["revisions"][arm].items())
    return changes

if __name__=="__main__":
    changes=review()
    assert {k for k,v in changes.items() if v}=={"","params","linear"}
    assert all(y<x for rows in changes.values() for _,_,x,y in rows)
    assert ("cases::cases::batch_256","steps",16971,15691) in changes[""]
    assert ("cases::cases::batch_256","builtin.range_check_builtin",1280,1024) in changes[""]
