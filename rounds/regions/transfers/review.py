"""Check the closed transfer loop proofs, receipts and adverse controls."""
import hashlib
import json
from pathlib import Path
import sys

import fixtures
import contract
import policy
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"language"))
import examples

BASE="bf7ad4e657962b4b6c74d9e373f8b7b2bc9a6439"
PILOT="be652719212f9049b3af90e520d37d7f022e7513"
FINAL="f9b5a7bb7936c62b85bff23dd2ba42b5f92346f8"
RC="builtin.range_check_builtin"
CONTROLS={"alias_inputs","debit_first","different_operands","earlier_credit","earlier_debit",
          "observed_failure","partial_state","repeated","starting_total","unrelated_credit"}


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
    pilot=load("pilot")
    control=load("control")
    assert [revisions[k]["commit"] for k in "AB"]==[BASE,FINAL]
    assert pilot["revisions"]["B"]["commit"]==PILOT
    assert pilot["revisions"]["A"]==revisions["A"]
    assert control["revisions"]["A"]==control["revisions"]["B"]==revisions["A"]
    assert not pair(control,fixtures.source(),130)
    assert trial==load("fixtures_two")
    assert control["samples"][0]==pilot["samples"][0]==trial["samples"][0]
    for stage in (pilot,trial):
        changes=pair(stage,fixtures.source(),130)
        before,after=[s["vm"] for s in stage["samples"][:2]]
        assert {x.split("::")[-1] for x in before if before[x]==after[x]}==CONTROLS
        print("Focused tests, wins / increases")
        for field in ("gas","steps",RC,"holes"):
            up=[(n,x,y) for n,k,x,y in changes if k==field and y>x]
            print(field,sum(k==field and x>y for _,k,x,y in changes),len(up))
            for case,x,y in up:
                name=case.split("::")[-1]
                assert field!="holes"
                if field==RC:
                    assert name.endswith(("_0","_1","_2")) and y-x<=2
                else:
                    assert name.endswith(("_0","_1")) or name.startswith("first_")
        for name in before:
            if name.split("::")[-1] in CONTROLS:
                continue
            if stage==trial:
                assert after[name]["gas"]<pilot["samples"][1]["vm"][name]["gas"]
            if name.endswith(("_8","_32","_96")) and not name.split("::")[-1].startswith(
                    ("first_","last_","exact_")):
                assert all(after[name][k]<before[name][k] for k in ("gas","steps",RC))
    app=load("language")
    assert app==load("repeat") and app["application"] and app["revisions"]==revisions
    earlyapp=load("pilot_language")
    assert not earlyapp["application"] and earlyapp["revisions"]==pilot["revisions"]
    for run in (earlyapp,app):
        changes=pair(run,examples.source(),146 if run["application"] else 59)
        assert {name.split("::")[-1] for name,*_ in changes}=={
            "batch_transfer_"+str(n) for n in (0,8,32,96)}
        assert all(y<x or name.endswith("_0") for name,_,x,y in changes)
        for row in changes:
            print(*row)
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    orders=load("orders")
    early=load("pilot_orders")
    for run in (early,orders):
        contract.review(run)
        before,after=run["trials"][1]["samples"][:2]
        assert all(after["contract"][k]<before["contract"][k] for k in ("sierra","bytecode"))
        for name,row in before["vm"].items():
            updated=after["vm"][name]
            if name.endswith(("empty","one")):
                assert updated["gas"]>row["gas"]
            else:
                assert all(updated[k]<row[k] for k in ("steps",RC,"gas"))
                assert updated["holes"]<=row["holes"]
    assert orders["trials"][0]==early["trials"][0] and orders["sources"]==early["sources"]
    assert orders["revisions"]["A"]==early["revisions"]["A"]
    assert early["revisions"]["B"]["commit"]==PILOT
    settings=load("policy")
    policy.review(settings)
    assembled=load("translation")
    for data in (settings,control,pilot,app,earlyapp,library,artifacts,orders,early):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],orders["revisions"],artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert orders["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert orders["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    translation.review(assembled)


if __name__=="__main__":
    main()
