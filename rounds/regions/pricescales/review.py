"""Replay the paired releases, arithmetic model and bound class certificate."""
import hashlib
import sys

import fixtures
import narrow_pairs
import contract
import portfolio
import models
import sites
from fixtures import HERE
from measure import verify
sys.path.insert(0,str(HERE.parent/"weighted"))
import qualify

A="7c54ebf09b3c9d7eb2904a89a8e26654cc7c691e"
B="327cadb770d22cb9f88a34c65572b0ee7f9e5833"


def load(name):
    return qualify.paired.loaded(HERE,name)


def pair_checks(versions,machine):
    first,second,direct=map(load,("previous","pairs","direct"))
    assert first["revisions"]==load("../fullratio/one")["revisions"]
    assert second["revisions"]==versions
    assert direct["revisions"]==dict(A=first["revisions"]["A"],B=versions["B"])
    assert all(data["machine"]==machine for data in (first,second,direct))
    source=hashlib.sha256(narrow_pairs.source().encode()).hexdigest()
    assert all(data["source"]==source for data in (first,second,direct))
    a,b=[x["vm"] for x in first["samples"][:2]]
    c,d=[x["vm"] for x in second["samples"][:2]]
    x,y=[x["vm"] for x in direct["samples"][:2]]
    assert b==c and x==a and y==d and len(a)==80
    results=[qualify.summary(verify(data)) for data in (first,second,direct)]
    assert results[0]==[[0,80],[0,80],[0,64],[0,80]]
    print("Narrow pairs, before, repair and net",results)
    return results


def broad(versions,machine):
    other={}
    for name,origin in (("weighted","weighted"),("limbs","limbprices"),
                        ("inline","linerates"),("full","fullratio")):
        data=load(name)
        assert data["machine"]==machine and data["revisions"]==versions
        assert data["source"]==load(f"../{origin}/one")["source"]
        other[name]=qualify.summary(verify(data))
        print(name,other[name])
    return other


def booked(versions,machine):
    portfolio.check()
    data=load("portfolio")
    contract.review(data)
    assert data["machine"]==machine
    for arm,tools in zip("AB",("control_links","links")):
        info=data["revisions"][arm]
        qualify.paired.graph(info,versions[arm])
        assert info["binary"]==versions[arm]["binary"]
        assert info["driver"]==load(tools)["classes"]["driver"]
    trial=data["trials"][1]
    for sample,(words,sierra) in zip(trial["samples"][:2],((1675,690),(1512,785)),strict=True):
        assert sample["contract"]["bytecode"]==words
        assert sample["contract"]["sierra"]==sierra
        assert set(sample["vm"])=={f"portfolio::tests::{case[0]}" for case in portfolio.CASES}
    for sample,wanted in zip(trial["samples"][:2],((90599,10976790,21526,73),
                             (56039,6786070,12054,585)),strict=True):
        stats=sample["vm"]["portfolio::tests::large"]
        assert tuple(stats[k] for k in qualify.FIELDS)==wanted
    deltas=qualify.summary(verify(trial))
    print("Portfolio",deltas)
    return deltas


def main():
    versions,machine,changed,neutral,broader,classes=qualify.check(HERE,(A,B),fixtures.source())
    broader.update(broad(versions,machine))
    pairs=pair_checks(versions,machine)
    dispatch=booked(versions,machine)
    assert models.receipt()==load("models")
    slots=load("sites")
    assert sites.receipt()==slots
    assert changed==[[169,0],[177,0],[150,0],[43,60]]
    controls={"dynamic","keep_product","reject_full_ceiling","reject_high","reject_zero"}
    assert neutral==controls|{f"scale_{kind}_{i}_{name}" for kind in ("narrow","up")
                               for i in range(3) for name in ("ordinary","cap","edge")}
    assert not classes
    assert dispatch==[[6,0],[6,0],[6,0],[0,6]]
    assert pairs[1]==[[80,0],[80,0],[64,0],[80,0]]
    assert pairs[2]==[[80,0],[80,0],[0,0],[0,60]]
    assert broader["commission"]==[[32,0],[33,0],[32,0],[25,4]]
    assert broader["weighted"]==[[1,0]]*4
    assert broader["full"]==[[13,0]]*4
    for name in ("language","wordprices","core","inline","limbs"):
        assert broader[name]==[[0,0]]*4,name
    assert len(slots["sites"])==10 and all(site["reachable"] for site in slots["sites"])
    assert (slots["mutations"],slots["kernel_rejected"])==(716,6)
    print("Price scale checks passed.")


if __name__=="__main__":
    main()
