"""Replay release pins, stable A/B comparisons and adverse resource deltas."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/"commission"))
import paired
from measure import verify


FIELDS=("steps","gas",paired.RC,"holes")


def summary(changes):
    counts=Counter((k,y<x) for _,k,x,y in changes)
    return [[counts[k,True],counts[k,False]] for k in FIELDS]


def check(folder,revisions,fixture):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    def load(name):
        return paired.loaded(folder,name)
    control=load("control")
    trial=load("one")
    assert trial==load("two")
    versions=trial["revisions"]
    assert [versions[a]["commit"] for a in "AB"]==list(revisions)
    assert versions["A"]==control["revisions"]["A"]==control["revisions"]["B"]
    assert versions["A"]["cargo_lock"]==versions["B"]["cargo_lock"]
    assert not verify(control)
    assert control["samples"][0]==trial["samples"][0]
    assert trial["source"]==control["source"]==sha256(fixture.encode()).hexdigest()
    assert not control["application"] and not trial["application"]
    a,b=[row["vm"] for row in trial["samples"][:2]]
    assert fixture.count("#[test]")==len(a)
    changes=verify(trial)
    primary=summary(changes)
    print(len(a),"cases, improved and increased, A and B totals")
    for field,counts in zip(FIELDS,primary,strict=True):
        print(field,*counts,*(sum(v.get(field,0) for v in arm.values()) for arm in (a,b)))
    neutral={k.split("::")[-1] for k in a if a[k]==b[k]}

    def before_after(name,count,origin):
        data=load(name)
        assert data["revisions"]==versions and data["machine"]==trial["machine"]
        assert data["source"]==load(origin)["source"]
        assert len(data["samples"][0]["vm"])==count
        return summary(verify(data))
    assert load("language")==load("repeat") and load("language")["application"]
    broader={"language":before_after("language",146,"../../language/one"),
             "commission":before_after("commission",172,"../commission/one"),
             "wordprices":before_after("wordprices",78,"../wordprices/one")}
    library=load("core")
    broader["core"]=summary(paired.core.review(library))
    assert library["revisions"]==versions
    artifacts=load("classes")
    paired.classes.review(artifacts)
    for row in (control,library,artifacts):
        assert row["machine"]==trial["machine"]
    for arm,name in zip("AB",("control_links","links")):
        paired.graph(artifacts["revisions"][arm],versions[arm])
        tools=load(name)
        paired.link_checks(tools,versions[arm])
        assert artifacts["revisions"][arm]["driver"]==tools["classes"]["driver"]
    left,right=[x["classes"] for x in artifacts["samples"][:2]]
    assert left.keys()==right.keys() and len(left)==7
    classes={k for k in left if left[k]!=right[k]}
    print("broader",broader)
    print("neutral",sorted(neutral))
    print("changed classes",sorted(classes))
    return versions,trial["machine"],primary,neutral,broader,classes


def dispatch(folder,versions,machine,entry,project):
    assert project["revisions"]==entry["revisions"]
    assert project["deps"]==entry["deps"]
    assert project["machine"]==entry["machine"]==machine
    for arm,name in zip("AB",("control_links","links")):
        info=project["revisions"][arm]
        paired.graph(info,versions[arm])
        assert info["binary"]==versions[arm]["binary"]
        assert project["drivers"][arm]["libs"]==entry["drivers"][arm]["libs"]
        side=paired.loaded(folder,name)["classes"]["libs"]
        assert side.items()<=project["drivers"][arm]["libs"].items()
