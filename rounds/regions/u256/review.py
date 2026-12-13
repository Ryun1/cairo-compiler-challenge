"""Verify the paired program, class, contract and assembled-word evidence."""
import hashlib
import json
from pathlib import Path

import fixtures
import adverse
import contract
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
BASE="7c2dd2c336ed0b4dfa0a5d88b72818ed638d8d7f"
PILOT="fb7389bd94cec2e242561b584216792c300a1f57"
FINAL="8f11aed72f9e2945998db26357ec5f3b3d3e99dd"
RC="builtin.range_check_builtin"


def load(key):
    return json.loads((HERE/(key+".json")).read_text())


def pair(data,source,count):
    assert not data["application"]
    assert data["source"]==hashlib.sha256(source.encode()).hexdigest()
    assert source.count("#[test]")==count==len(data["samples"][0]["vm"])
    return verify(data)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    trial=load("fixtures_one")
    revisions=trial["revisions"]
    pilot=load("pilot")
    assert [revisions[k]["commit"] for k in "AB"]==[BASE,FINAL]
    assert pilot["revisions"]["B"]["commit"]==PILOT
    assert pilot["revisions"]["A"]==revisions["A"]
    assert pilot["samples"]==trial["samples"]
    for key,control,first,source,count in (
        ("fixtures","control","pilot",fixtures.source(),56),
        ("adverse","adverse_control","adverse_pilot",adverse.source(),13),
    ):
        same=load(control)
        assert same["revisions"]["A"]==same["revisions"]["B"]==revisions["A"]
        assert not pair(same,source,count)
        initial=load(first)
        assert initial["revisions"]==pilot["revisions"]
        bad=pair(initial,source,count)
        if key=="adverse":
            assert {n.split("::")[-1] for n,k,x,y in bad if k=="gas" and y>x}=={
                "known_mixed","all_constant","one_dynamic","maximum"}
        candidate=load(key+"_one")
        assert candidate==load(key+"_two")
        assert candidate["revisions"]==revisions
        assert candidate["machine"]==initial["machine"]==same["machine"]==trial["machine"]
        assert candidate["samples"][0]==initial["samples"][0]==same["samples"][0]
        changes=pair(candidate,source,count)
        rises=[(n,k,x,y) for n,k,x,y in changes if y>x]
        assert all(("early_" in n and k in ("steps",RC))
                   or (n.endswith("full_carry_linear_3") and k=="holes") for n,k,x,y in rises)
        print(key,count,"tests, increases",[(k,sum(field==k for _,field,_,_ in rises))
                                             for k in ("steps",RC,"holes")])
        old,new=[s["vm"] for s in candidate["samples"][:2]]
        if key=="fixtures":
            for graph in translation.CASES:
                for path,checks in (("no_carry",16),("full_carry",32)):
                    name=f"cases::cases::{path}_{graph}"
                    assert old[name]["steps"]>new[name]["steps"]
                    assert old[name]["gas"]>new[name]["gas"]
                    assert new[name][RC]==checks
            for name in old:
                if name.endswith(("linear_2","earlier_error","observable_error",
                                  "negative_controls","cancellation")):
                    assert old[name]==new[name]
        else:
            for name in ("custom","disconnected","known_mixed","one_dynamic","maximum","all_constant"):
                assert old["cases::cases::"+name]==new["cases::cases::"+name]
            assert new["cases::cases::long_zero"][RC]==4
    app=load("language")
    assert app==load("repeat") and app["application"] and app["revisions"]==revisions
    assert app["source"]==load("../../language/one")["source"]
    assert len(app["samples"][0]["vm"])==146 and not verify(app)
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    orders=load("orders")
    contract.review(orders)
    early=load("order_pilot")
    assert orders["trials"]==early["trials"] and orders["sources"]==early["sources"]
    assert orders["revisions"]["A"]==early["revisions"]["A"]
    assert early["revisions"]["B"]["commit"]==PILOT
    before,after=orders["trials"][1]["samples"][:2]
    assert all(after["contract"][k]<before["contract"][k] for k in ("sierra","bytecode"))
    assert all(after["vm"][name][k]<row[k] for name,row in before["vm"].items()
               for k in ("steps",RC,"gas","holes"))
    assembled=load("translation")
    for data in (app,library,artifacts,orders,early):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (orders["revisions"],artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert orders["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert orders["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    translation.review(assembled)


if __name__=="__main__":
    main()
