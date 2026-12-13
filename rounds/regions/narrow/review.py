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
BASE="d36b7f1c675b916090680f1ea2e6950113681a52"
PILOT="16845a650a57ecd6491667ed3e46e093e583d6f1"
FINAL="3d15495d797e3c0891c487eb854cbad7f0ee031b"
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
    for key,control,first,source,count in (
        ("fixtures","control","pilot",fixtures.source(),155),
        ("adverse","adverse_control","adverse_pilot",adverse.source(),14),
    ):
        same=load(control)
        assert same["revisions"]["A"]==same["revisions"]["B"]==revisions["A"]
        assert not pair(same,source,count)
        initial=load(first)
        assert initial["revisions"]==pilot["revisions"]
        bad=pair(initial,source,count)
        def half(width):
            return {f"{p}_{t}_{width}" for p in ("small","large","first","last","drain")
                    for t in ("half","hybrid")}
        regressions=half(3)|{"full_carry"} if key=="fixtures" else {"full_then_narrow"}
        assert {n.split("::")[-1] for n,k,x,y in bad if k=="gas" and y>x}==regressions
        rejected=regressions|half(4)|half(5) if key=="fixtures" else regressions
        candidate=load(key+"_one")
        assert candidate==load(key+"_two")
        assert candidate["revisions"]==revisions
        assert candidate["machine"]==initial["machine"]==same["machine"]==trial["machine"]
        assert candidate["samples"][0]==initial["samples"][0]==same["samples"][0]
        changes=pair(candidate,source,count)
        rises=[(n,k,x,y) for n,k,x,y in changes if y>x]
        assert all(any(t in n for t in ("early_failure_","first_")) and k in ("steps",RC)
                   for n,k,x,y in rises)
        print(key,count,"tests, improves and increases")
        for field in ("gas","steps",RC,"holes"):
            print(field,sum(k==field and x>y for _,k,x,y in changes),
                  sum(k==field for _,k,_,_ in rises))
        old,new=[s["vm"] for s in candidate["samples"][:2]]
        for name in old:
            if name.split("::")[-1] in rejected:
                assert old[name]==new[name]
            else:
                assert new[name]==initial["samples"][1]["vm"][name]
        if key=="fixtures":
            for width in translation.CASES:
                for path in ("small","large","drain"):
                    name=f"cases::cases::{path}_{width}"
                    assert old[name]["steps"]>new[name]["steps"]
                    assert old[name]["gas"]>new[name]["gas"]
                    assert old[name][RC]>new[name][RC]
            for name in old:
                if name.endswith(("escaped","custom_failure","custom_debit_failure",
                                  "preserve_user_code","static_scalars","no_high")):
                    assert old[name]==new[name]
        else:
            assert new["cases::cases::limit_256"][RC]==1
            assert new["cases::cases::limit_257"][RC]==6
            assert new["cases::cases::cutoff_low"][RC]==3
            assert new["cases::cases::cutoff_high"][RC]==5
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
    early=load("pilot_orders")
    assert orders["trials"]==early["trials"] and orders["sources"]==early["sources"]
    assert orders["revisions"]["A"]==early["revisions"]["A"]
    assert early["revisions"]["B"]["commit"]==PILOT
    before,after=orders["trials"][1]["samples"][:2]
    assert all(after["contract"][k]<before["contract"][k] for k in ("sierra","bytecode"))
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        if name.endswith("empty"):
            assert updated==row
        else:
            assert all(updated[k]<row[k] for k in ("steps",RC,"gas"))
            assert updated["holes"]<=row["holes"]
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
