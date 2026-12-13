"""Recheck route costs, instability, ordered effects, proofs and transfer."""
import hashlib
import importlib.util
import json
from pathlib import Path

import fixtures
import effects
import contract
import costs
import negative
import policy
import translation
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent
BASE="bd1ebd09c6b0263c1c6f0c54b7697c450038b7fc"
FINAL="9591728244da188701ceb0ba8e7c64432c2610d2"


def load(key):
    return json.loads((HERE/(key+".json")).read_text())


def suite(label,relative):
    spec=importlib.util.spec_from_file_location(label,HERE/relative)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.source()


def changes(data,source,count):
    assert data["source"]==hashlib.sha256(source.encode()).hexdigest()
    assert source.count("#[test]")+(87 if data["application"] else 0)==count
    assert count==len(data["samples"][0]["vm"])
    return verify(data)


def improvements(diff,steps,holes):
    assert all(x>y and k in ("gas","steps","holes") for _,k,x,y in diff)
    assert [sum(k==field for _,k,_,_ in diff) for field in ("gas","steps","holes")]==[steps,steps,holes]


def exact(a,b,keys):
    predicted=costs.compare(*keys)
    for k in a.keys()|b.keys():
        assert a.get(k,0)-b.get(k,0)==predicted.get(k,0)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    trial=load("fixtures_one")
    revisions=trial["revisions"]
    assert [revisions[k]["commit"] for k in "AB"]==[BASE,FINAL]
    for name,control,source,count,steps,holes in (
        ("fixtures","base",fixtures.source(),200,180,60),
        ("effects","effects_base",effects.source(),13,7,6),
    ):
        data=load(name+"_one")
        assert data==load(name+"_two")
        assert data["revisions"]==revisions
        ctrl=load(control)
        assert ctrl["machine"]==data["machine"]==trial["machine"]
        assert ctrl["revisions"]["A"]==ctrl["revisions"]["B"]==revisions["A"]
        assert not changes(ctrl,source,count)
        assert ctrl["samples"][0]==data["samples"][0]
        improvements(changes(data,source,count),steps,holes)
        print(name,count,"cases",steps,"gas and step reductions,",holes,"hole reductions")

    a,b=[s["vm"] for s in trial["samples"][:2]]
    for n,row in a.items():
        name,mode,size=n.split("::")[-1].rsplit("_",2)
        exact(row,b[n],(name,int(size),mode))
    print("All measured step, hole, gas and builtin deltas match the path model")

    for label,relative,count,steps,holes in (
        ("applications","../advance/applications.py",46,7,3),
        ("streams","../../bytestream/cases.py",116,0,0),
        ("totals","../multitotal/fixtures.py",70,0,0),
        ("language","../../language/examples.py",146,0,0),
    ):
        data=load(label)
        if label=="language":
            assert data==load("repeat")
        assert data["revisions"]==revisions and data["machine"]==trial["machine"]
        improvements(changes(data,suite(label,relative),count),steps,holes)
        print(label,count,"cases",steps,"improvements")
    library=load("core")
    assert not core.review(library) and library["revisions"]==revisions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]

    book=load("orderbook")
    contract.review(book)
    improvements(verify(book["trials"][1]),10,8)
    before,after=book["trials"][1]["samples"][:2]
    assert (before["contract"]["bytecode"],after["contract"]["bytecode"])==(735,756)
    assert (before["contract"]["sierra"],after["contract"]["sierra"])==(479,482)
    assert before["contract"]["compiled_hash"]!=after["contract"]["compiled_hash"]
    for name,row in before["vm"].items():
        updated=after["vm"][name]
        assert updated["holes"]==6
        if name.endswith("empty"):
            assert updated==row
        else:
            assert updated["gas"]<row["gas"] and updated["steps"]<row["steps"]

    settings=load("policy")
    policy.review(settings)
    assert set(settings["limits"])=={"disabled"}
    for result in settings["trials"].values():
        assert not verify(result)
    assembled=load("translation")
    for data in (settings,library,artifacts,book):
        assert data["machine"]==trial["machine"]
    for arm in "AB":
        for key in ("tree","commit","cargo_lock"):
            for row in (settings["revisions"],book["revisions"],artifacts["revisions"],assembled["compilers"]):
                assert row[arm][key]==revisions[arm][key]
        assert book["revisions"][arm]["binary"]==revisions[arm]["binary"]
        assert book["revisions"][arm]["driver"]==artifacts["revisions"][arm]["driver"]
    sizes={"select_indices":(138,159),"select_prices":(138,159),"select_rows":(137,158),
           "match_positions":(130,155),"running_check":(129,149)}
    for name,row in assembled["programs"].items():
        assert tuple(len(row[k]["words"]) for k in "AB")==sizes[name]
    assert assembled["proof"]["continuations"]==14 and assembled["proof"]["rejections"]==103
    translation.review(assembled)
    costs.review(assembled["programs"])
    negative.review(assembled["programs"])


if __name__=="__main__":
    main()
