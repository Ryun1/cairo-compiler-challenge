"""Replay index bound qualification and protect the negative cases."""
import hashlib
import json
from pathlib import Path
import sys

import fixtures
import edges
import contract
import policy
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"language"))
import examples

BASE="dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91"
FINAL="48413c59a55bf31f09b399913b4ed79e47d8f06f"
RC="builtin.range_check_builtin"


def load(key):
    return json.loads((HERE/(key+".json")).read_text())


def pair(data,source,count):
    assert data["source"]==hashlib.sha256(source.encode()).hexdigest()
    assert source.count("#[test]")+(87 if data["application"] else 0)==count
    assert count==len(data["samples"][0]["vm"])
    return verify(data)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    trial=load("fixtures_one")
    revisions=trial["revisions"]
    assert [revisions[k]["commit"] for k in "AB"]==[BASE,FINAL]
    for label,aa,src,size in (
        ("fixtures","control",fixtures.source(),101),("edge","edge_control",edges.source(),10)
    ):
        data=load(label+"_one")
        assert data==load(label+"_two")
        control=load(aa)
        assert control["revisions"]["A"]==control["revisions"]["B"]==revisions["A"]
        assert not pair(control,src,size)
        assert control["samples"][0]==data["samples"][0]
        assert data["revisions"]==revisions
        assert data["machine"]==control["machine"]==trial["machine"]
        changes=pair(data,src,size)
        print(label,size,"tests, wins / increases")
        for field in ("gas","steps",RC,"holes"):
            up=[(n,x,y) for n,k,x,y in changes if k==field and y>x]
            print(field,sum(k==field and x>y for _,k,x,y in changes),len(up))
            for case,x,y in up:
                assert label=="fixtures" and field!="holes"
                assert case.endswith(("_1","_2")) and y-x<=540
        before,after=[s["vm"] for s in data["samples"][:2]]
        controls={"early_overflow","starting_offset","reset_counter","skipped_increment",
                  "viewed_prefix","unsafe_product","decrement","overflow_second"}
        for case in before:
            name=case.split("::")[-1]
            if name in controls or name.startswith("past_bound_") or name.endswith("_0"):
                assert before[case]==after[case]
            if name.endswith(("_8","_16","_32","_96")) and not name.startswith("past_bound_"):
                assert all(after[case][k]<before[case][k] for k in ("gas","steps",RC))
    app=load("language")
    assert app==load("repeat") and app["application"] and app["revisions"]==revisions
    changes=pair(app,examples.source(),146)
    assert {name.split("::")[-1] for name,*_ in changes}=={
        "indexed_"+str(n) for n in (8,32,96)}
    assert all(y<x for _,_,x,y in changes)
    for row in changes:
        print(*row)
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    orders=load("orders")
    contract.review(orders)
    before,after=orders["trials"][1]["samples"][:2]
    assert (before["contract"]["bytecode"],after["contract"]["bytecode"])==(1688,1716)
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        if name.endswith("empty"):
            assert updated==row
        elif name.endswith("one"):
            assert updated["gas"]-row["gas"]==270
        else:
            assert all(updated[k]<row[k] for k in ("steps",RC,"gas"))
            assert updated["holes"]==row["holes"]
    settings=load("policy")
    policy.review(settings)
    assembled=load("translation")
    for data in (settings,app,library,artifacts,orders):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],orders["revisions"],
                        artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert orders["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert orders["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    translation.review(assembled)


if __name__=="__main__":
    main()
