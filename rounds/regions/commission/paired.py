"""Shared release checks for the isolated quotient and price expression passes."""
import hashlib
import json
from pathlib import Path

import classes
import core
from measure import digest, verify

FRONTIER="a34e53e08846f0c69c2657983905ac0af464baf0"
RC="builtin.range_check_builtin"


def loaded(folder,name):
    return json.loads((folder/(name+".json")).read_text())


def graph(row,reference):
    assert all(row[k]==reference[k] for k in ("tree","commit","cargo_lock"))


def link_checks(info,revision):
    here=Path(__file__).resolve().parent
    graph(info["graph"],revision)
    assert info["compiler"]==revision["binary"]
    assert info["linker"]==digest(here/"../contracts/link.py")
    assert info["client"]==digest(here/"link_tools.py")
    assert info["words"]["source"]==digest(here/"../u256/words.rs")
    if "classes" in info:
        assert info["classes"]["source"]==digest(here/"../../flow/classes.rs")
        assert info["classes"]["libs"]==info["words"]["libs"]


def check(folder,commit,fixture,count,neutral,expected):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    def load(name):
        return loaded(folder,name)
    control=load("control")
    trial=load("one")
    assert trial==load("two")
    versions=trial["revisions"]
    assert [versions[a]["commit"] for a in "AB"]==[FRONTIER,commit]
    assert versions["A"]==control["revisions"]["A"]==control["revisions"]["B"]
    assert not verify(control)
    assert control["samples"][0]==trial["samples"][0]
    assert trial["source"]==control["source"]==hashlib.sha256(fixture.encode()).hexdigest()
    assert not control["application"] and not trial["application"]
    a,b=[row["vm"] for row in trial["samples"][:2]]
    assert fixture.count("#[test]")==count==len(a)
    changes=verify(trial)
    for f,counts in zip(("steps","gas",RC,"holes"),expected,strict=True):
        totals=(sum(x>y and k==f for _,k,x,y in changes),sum(y>x and k==f for _,k,x,y in changes))
        assert totals==counts
        print(f,"improved and increased",*totals,"totals",sum(v.get(f,0) for v in a.values()),
              sum(v.get(f,0) for v in b.values()))
    assert all(k=="holes" or y<x for _,k,x,y in changes)
    assert {k.split("::")[-1] for k in a if a[k]==b[k]}==neutral
    assert all(a[k]["steps"]+a[k]["holes"]>=b[k]["steps"]+b[k]["holes"] for k in a)

    app=load("language")
    assert app==load("repeat") and app["application"]
    assert app["source"]==load("../../language/one")["source"]
    assert len(app["samples"][0]["vm"])==146 and not verify(app)
    library=load("core")
    assert not core.review(library)
    assert app["revisions"]==library["revisions"]==versions
    artifacts=load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    for row in (control,app,library,artifacts):
        assert row["machine"]==trial["machine"]
    for arm in "AB":
        graph(artifacts["revisions"][arm],versions[arm])
    tools=load("links")
    link_checks(tools,versions["B"])
    assert artifacts["revisions"]["B"]["driver"]==tools["classes"]["driver"]
    return versions,trial["machine"]
