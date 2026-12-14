"""Recreate the arithmetic proofs and independently check release evidence."""
import sys

import fixtures
import contract
import vault
import oz
import models
import sites
from fixtures import HERE
from measure import verify
sys.path.insert(0,str(HERE.parent/"weighted"))
import qualify

A="327cadb770d22cb9f88a34c65572b0ee7f9e5833"
B="dd20f46a1f74c836c7eb80f96b1d883cb9836b2b"


def load(name):
    return qualify.paired.loaded(HERE,name)


def broad(versions,machine):
    other={}
    for name,origin in (("weighted","weighted"),("limbs","limbprices"),
                        ("inline","linerates"),("full","fullratio"),("scales","pricescales")):
        data=load(name)
        assert data["machine"]==machine and data["revisions"]==versions
        assert data["source"]==load(f"../{origin}/one")["source"]
        other[name]=qualify.summary(verify(data))
        print(name,other[name])
    return other


def booked(versions,machine):
    vault.check()
    data=load("vault")
    contract.review(data)
    assert data["machine"]==machine
    for arm,tools in zip("AB",("control_links","links")):
        info=data["revisions"][arm]
        qualify.paired.graph(info,versions[arm])
        assert info["binary"]==versions[arm]["binary"]
        assert info["driver"]==load(tools)["classes"]["driver"]
    trial=data["trials"][1]
    for sample,words,sierra,expected in zip(trial["samples"][:2],(2215,2072),(895,944),
            ((128313,16188726,28698,7527),(113465,14440246,25114,6247)),strict=True):
        row=sample["vm"]["vault::tests::batch"]
        assert tuple(row[k] for k in qualify.FIELDS)==expected
        assert sample["contract"]["bytecode"]==words and sample["contract"]["sierra"]==sierra
        assert set(sample["vm"])=={f"vault::tests::{case[0]}" for case in vault.CASES}
    deltas=qualify.summary(verify(trial))
    print("Vault",deltas)
    return deltas


def original(versions,machine):
    data=load("upstream")
    assert data["revisions"]==versions and data["machine"]==machine
    deltas=qualify.summary(oz.review(data))
    print("Unmodified upstream tests",deltas)
    return deltas


def main():
    versions,machine,changed,neutral,broader,classes=qualify.check(HERE,(A,B),fixtures.source())
    broader.update(broad(versions,machine))
    dispatch=booked(versions,machine)
    upstream=original(versions,machine)
    assert models.receipt()==load("models")
    slots=load("sites")
    assert sites.receipt()==slots
    assert len(slots["sites"])==8 and all(site["reachable"] for site in slots["sites"])
    assert (slots["mutations"],slots["kernel_rejected"])==(2148,6)
    assert changed==[[96,0]]*4
    assert neutral=={"other_type","wrapped","shadow"}|{f"oz_divzero_{m}"
                         for m in ("ceil","expand","floor","trunc")}
    assert dispatch==[[7,0]]*4 and upstream==[[5,0]]*4
    assert not classes
    assert broader.pop("core")==[[12,0],[14,0],[12,0],[14,0]]
    assert all(v==[[0,0]]*4 for v in broader.values())
    print("Mixed-radix product checks passed.")


if __name__=="__main__":
    main()
