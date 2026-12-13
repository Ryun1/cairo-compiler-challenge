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
BASE="31eece53498ceca9814ea5f98a375a0867cd923b"
PILOT="acb98158e7be539bd1d9480b5cd9c05a2c95f161"
FINAL="d36b7f1c675b916090680f1ea2e6950113681a52"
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
        ("fixtures","control","pilot",fixtures.source(),69),
        ("adverse","adverse_control","adverse_pilot",adverse.source(),16),
    ):
        same=load(control)
        assert same["revisions"]["A"]==same["revisions"]["B"]==revisions["A"]
        assert not pair(same,source,count)
        initial=load(first)
        assert initial["revisions"]==pilot["revisions"]
        bad=pair(initial,source,count)
        rejected={"converted_words","converted_failure"} if key=="fixtures" else {
            "known_narrow","known_half","repeated_error","same_input"}
        assert {n.split("::")[-1] for n,k,x,y in bad if k=="gas" and y>x}==rejected
        candidate=load(key+"_one")
        assert candidate==load(key+"_two")
        assert candidate["revisions"]==revisions
        assert candidate["machine"]==initial["machine"]==same["machine"]==trial["machine"]
        assert candidate["samples"][0]==initial["samples"][0]==same["samples"][0]
        changes=pair(candidate,source,count)
        rises=[(n,k,x,y) for n,k,x,y in changes if y>x]
        assert all((any(t in n for t in ("early_","middle_","minimum_")) and k in ("steps",RC))
                   or k=="holes" for n,k,x,y in rises)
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
            for n in translation.CASES:
                for path,checks in (("no_borrow",32),("full_borrow",16)):
                    name=f"cases::cases::{path}_debit_{n}"
                    assert old[name]["steps"]>new[name]["steps"]
                    assert old[name]["gas"]>new[name]["gas"]
                    assert new[name][RC]==checks
            for name in old:
                if name.endswith(("debit_2","earlier_error","observable_error","custom_sub",
                                  "negative_controls","cancellation","invalid_rhs")):
                    assert old[name]==new[name]
        else:
            for name in ("disconnected","known_mixed","one_dynamic","negative_literal","all_constant"):
                assert old["cases::cases::"+name]==new["cases::cases::"+name]
            assert new["cases::cases::cap_256"][RC]==2
            assert new["cases::cases::cap_257"][RC]==4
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
            assert (updated["holes"]>row["holes"])==name.endswith("batch_borrow")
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
