"""Replay narrow synthesis after cancellation, application and class controls."""
import json
from pathlib import Path
import runpy
import footprint

HERE=Path(__file__).resolve().parent

def review():
    verify=runpy.run_path(str(HERE.parent/"relation/review.py"))["verify_all"]
    changes=verify(HERE,*footprint.PINS.values(),"residual/fixtures.py",618,
        extras=("signedmul/Product.lean","linearmul/Atoms.lean","residual/Pair.lean"),more={"end":("endpoint/fixtures.py",362),"linear":("relation/fixtures.py",564),
        "product":("linearmul/fixtures.py",535),"mul":("signedmul/fixtures.py",287)})
    classes=json.loads((HERE/"classes.json").read_text())
    footprint.review(classes)
    ref=json.loads((HERE/"one.json").read_text())
    assert ref["machine"]==classes["machine"]
    for key,arm in zip(footprint.PINS,"AB"):
        assert all(classes["revisions"][key][k]==v for k,v in ref["revisions"][arm].items())
    assert not any(changes[key] for key in changes if key)
    for name,field,before,after in changes[""]:
        assert not any(k in name for k in ("_opposite_","_different_","_join_"))
        assert after<before
    assert sum(f=="gas" for _,f,_,_ in changes[""])==409
    assert ("cases::cases::batch_256","steps",21326,20302) in changes[""]
    assert ("cases::cases::batch_256","gas",2478240,2357920) in changes[""]
    assert ("cases::cases::batch_256","builtin.range_check_builtin",1282,1026) in changes[""]
    return changes


if __name__=="__main__":
    changes=review()
