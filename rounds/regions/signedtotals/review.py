"""Recheck signed total bounds, adverse user outcomes and compiler receipts."""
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
BASE="c06331688d5c1b677c9b4969c330dbb34461ab03"
FINAL="a31b108a090c4be0e3d923d394f659e15fb7d200"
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
    assert not pair(control,fixtures.source(),119)
    assert control["machine"]==trial["machine"]
    assert control["samples"][0]==trial["samples"][0]
    changes=pair(trial,fixtures.source(),119)
    for field in ("gas","steps",RC,"holes"):
        up=[(n,x,y) for n,k,x,y in changes if k==field and y>x]
        print(field,"decreased",sum(k==field and x>y for _,k,x,y in changes),"increased",len(up))
        for case,x,y in up:
            assert case.endswith(("_0","_1"))
            assert y-x<={"gas":640,"steps":5,RC:2}[field]
    before,after=[s["vm"] for s in trial["samples"][:2]]
    for name,row in before.items():
        case=name.split("::")[-1]
        root,_,size=case.rpartition("_")
        if root in translation.RETAIN or (root not in fixtures.CASES and case not in {"alias","missing_second","opposing_minima"}):
            assert row==after[name]
        elif size in {"3","8","32","96","256"}:
            assert all(after[name][k]<row[k] for k in ("gas","steps",RC))
    side=load("effects_one")
    assert side==load("effects_two")
    assert side["revisions"]==revisions and side["machine"]==trial["machine"]
    unchanged=load("effects_control")
    assert unchanged["revisions"]==control["revisions"]
    assert not pair(unchanged,effects.source(),8)
    assert unchanged["samples"][0]==side["samples"][0]
    order=pair(side,effects.source(),8)
    assert len(order)==18 and all(x>y for _,_,x,y in order)
    print("preserved application failures, writes and final tick, 6 improvements")
    for label,relative,count,repeat in (
        ("applications_one","../advance/applications.py",46,"applications_two"),
        ("unsigned_one","../indexsum/fixtures.py",101,"unsigned_two"),
        ("products","../../signedmul/fixtures.py",287,None),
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
    ledger=load("ledger")
    contract.review(ledger)
    before,after=ledger["trials"][1]["samples"][:2]
    assert (before["contract"]["bytecode"],after["contract"]["bytecode"])==(1721,1702)
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        if name.endswith("empty"):
            assert updated==row
        elif name.endswith("one"):
            assert updated["gas"]-row["gas"]==640
        else:
            assert all(updated[k]<row[k] for k in ("steps",RC,"gas"))
        assert updated["holes"]==row["holes"]
    settings=load("policy")
    policy.review(settings)
    assert set(settings["limits"])=={"disabled"}
    for result in settings["trials"].values():
        assert not verify(result)

    assembled=load("translation")
    for data in (settings,library,artifacts,ledger):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],ledger["revisions"],
                        artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert ledger["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert ledger["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    for name,row in assembled["programs"].items():
        saved=len(row["A"]["words"])-len(row["B"]["words"])
        assert saved==(0 if name in translation.RETAIN else 12)
    translation.review(assembled)


if __name__=="__main__":
    main()
