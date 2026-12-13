"""Recheck independent total bounds, adverse user outcomes and compiler receipts."""
import hashlib
import importlib.util
import json
from pathlib import Path

import fixtures
import effects
import contract
import policy
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
BASE="a31b108a090c4be0e3d923d394f659e15fb7d200"
FINAL="15db272875cfcd5a05a7ca8dc07de38d5400ef10"
RC="builtin.range_check_builtin"


def load(key):
    return json.loads((HERE/(key+".json")).read_text())


def suite(label,relative):
    spec=importlib.util.spec_from_file_location(label,HERE/relative)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.source()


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
    assert trial==load("fixtures_two")
    control=load("control")
    assert control["revisions"]["A"]==control["revisions"]["B"]==revisions["A"]
    assert not pair(control,fixtures.source(),70)
    assert control["machine"]==trial["machine"]
    assert control["samples"][0]==trial["samples"][0]
    changes=pair(trial,fixtures.source(),70)
    for field in ("gas","steps",RC,"holes"):
        up=[(n,x,y) for n,k,x,y in changes if k==field and y>x]
        print(field,"decreased",sum(k==field and x>y for _,k,x,y in changes),"increased",len(up))
        for case,x,y in up:
            assert case.endswith(("_1","positions_2"))
            assert y-x<={"gas":1750,"steps":14,RC:5}[field]
    before,after=[s["vm"] for s in trial["samples"][:2]]
    for name,row in before.items():
        case=name.split("::")[-1]
        root,_,size=case.rpartition("_")
        assert root in translation.CASES
        if size=="0":
            assert row==after[name]
        elif int(size)>=3:
            assert all(after[name][k]<row[k] for k in ("gas","steps"))
            assert (after[name][RC]==row[RC]) if case=="positions_3" else (after[name][RC]<row[RC])
    side=load("effects_one")
    assert side==load("effects_two")
    assert side["revisions"]==revisions and side["machine"]==trial["machine"]
    unchanged=load("effects_control")
    assert unchanged["revisions"]==control["revisions"]
    assert not pair(unchanged,effects.source(),14)
    assert unchanged["samples"][0]==side["samples"][0]
    order=pair(side,effects.source(),14)
    assert len(order)==36 and all(x>y for _,_,x,y in order)
    print("preserved application failures, writes and final tick, 12 improvements")
    for label,relative,count,repeat in (
        ("applications","../advance/applications.py",46,None),
        ("unsigned","../indexsum/fixtures.py",101,None),
        ("signed","../signedtotals/fixtures.py",119,None),
        ("language","../../language/examples.py",146,"repeat"),
    ):
        data=load(label)
        if repeat:
            assert data==load(repeat)
        assert data["revisions"]==revisions and data["machine"]==trial["machine"]
        assert not pair(data,suite(label,relative),count)
        print(label,count,"unchanged")
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    inventory=load("inventory")
    contract.review(inventory)
    before,after=inventory["trials"][1]["samples"][:2]
    assert (before["contract"]["bytecode"],after["contract"]["bytecode"])==(1314,1293)
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        if name.endswith("_0"):
            assert updated==row
        elif name.endswith("_1"):
            assert updated["gas"]-row["gas"]==1010
        else:
            assert all(updated[k]<row[k] for k in ("steps","gas"))
            assert (updated[RC]==row[RC]) if name.endswith("_2") else (updated[RC]<row[RC])
        assert updated["holes"]==row["holes"]
    settings=load("policy")
    policy.review(settings)
    assert set(settings["limits"])=={"disabled"}
    for result in settings["trials"].values():
        assert not verify(result)

    assembled=load("translation")
    for data in (settings,library,artifacts,inventory):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],inventory["revisions"],
                        artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert inventory["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert inventory["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    sizes={"movements":(251,238),"moments":(254,241),"positions":(210,230),
           "covariance":(488,419),"risk":(381,350),"inventory":(382,356),"revenue":(228,243)}
    for name,row in assembled["programs"].items():
        assert tuple(len(row[k]["words"]) for k in "AB")==sizes[name]
    translation.review(assembled)


if __name__=="__main__":
    main()
