"""Recheck paired cursor measurements, mutations, eligible loops and adverse controls."""
import hashlib
import json
from pathlib import Path
import sys

import applications
sys.path.insert(0,str(applications.HERE))
import fixtures
import edges
import contract
import policy
import translation
import classes
import core
import signature
from measure import verify

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"language"))
import examples

BASE="48413c59a55bf31f09b399913b4ed79e47d8f06f"
FINAL="46e53d7d3bebb5664cd3e7fa0b8b252692f75cc9"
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
    for label,src,size in (
        ("applications",applications.source(),46),
        ("fixtures",fixtures.source(),101),
        ("edge",edges.source(),10),
    ):
        data=load(label+"_one")
        assert data==load(label+"_two")
        assert data["revisions"]==revisions and data["machine"]==trial["machine"]
        if label=="applications":
            control=load("control")
            assert control["revisions"]["A"]==control["revisions"]["B"]==revisions["A"]
            assert not pair(control,src,size)
            assert control["machine"]==trial["machine"]
            assert control["samples"][0]==data["samples"][0]
        else:
            previous=load("../indexsum/"+label+"_one")
            assert previous["revisions"]["B"]==revisions["A"]
            pair(previous,src,size)
            assert previous["samples"][1]["vm"]==data["samples"][0]["vm"]
        changes=pair(data,src,size)
        print(label,size,"tests, wins / increases")
        for field in ("gas","steps",RC,"holes"):
            up=[(n,x,y) for n,k,x,y in changes if k==field and y>x]
            print(field,sum(k==field and x>y for _,k,x,y in changes),len(up))
            for case,x,y in up:
                name=case.split("::")[-1]
                if field=="holes":
                    assert label=="applications" and name.startswith(("search_","filter_"))
                else:
                    assert field in ("gas","steps") and y-x<=300
                    assert name in {"diff_0","diff_1","search_0","search_1","filter_0",
                                    "first_empty","early_overflow"}
        before,after=[s["vm"] for s in data["samples"][:2]]
        controls={"reset_counter","skipped_increment","decrement","skipped_read",
                  "different_index","extra_read","nonzero","repeated_read"}
        for case in before:
            name=case.split("::")[-1]
            if name in controls:
                assert before[case]==after[case]
            if name.endswith(("_8","_16","_32","_96")):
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
    x,y=[sample["classes"] for sample in artifacts["samples"][:2]]
    assert x.keys()==y.keys() and len(x)==7
    assert {name for name in x if x[name]!=y[name]}=={"sha256","blake2s"}
    for mode in signature.MODES:
        assert x[mode]["bytecode"]-y[mode]["bytecode"]==9
        assert x[mode]["selectors"]==y[mode]["selectors"]
        assert x[mode]["abi"]==y[mode]["abi"]
    accounts=load("signatures")
    signature.review(accounts)
    for mode in signature.MODES:
        changes=verify(dict(samples=accounts[mode]))
        assert changes and all(y<x for _,_,x,y in changes)
    orders=load("orders")
    contract.review(orders)
    before,after=orders["trials"][1]["samples"][:2]
    assert (before["contract"]["bytecode"],after["contract"]["bytecode"])==(1716,1701)
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        if name.endswith("empty"):
            assert updated==row
        else:
            assert all(updated[k]<row[k] for k in ("steps",RC,"gas"))
            assert updated["holes"]==row["holes"]
    settings=load("policy")
    policy.review(settings)
    assembled=load("translation")
    for data in (settings,app,library,artifacts,accounts,orders):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],orders["revisions"],
                        artifacts["revisions"],accounts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert orders["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert orders["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    indexed=load("../indexsum/translation")
    for key,row in assembled["programs"].items():
        assert row["A"]==indexed["programs"][key]["B"]
        assert len(row["B"]["words"])<len(row["A"]["words"])
    translation.review(assembled)


if __name__=="__main__":
    main()
