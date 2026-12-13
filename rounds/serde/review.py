"""Review all paired counters, rejected observations, artifacts and Lean checks."""
import argparse
import hashlib
import json
import sys

import cases
from cases import HERE,bench
import core
import emit
import gas
import verify
import widefields
sys.path.insert(0,str(HERE.parent/"language"))
import examples

A="dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91"
P="bea3bc65705699862136ab8e3e7c18cb4bcf06fb"
B="0d60b04270991ff22d47b6f1159f78fbabc3cc00"


def read(label):
    return json.loads((HERE/(label+".json")).read_text())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def typed(data,src,application=False):
    assert data["source"]==sha(src)
    assert data["application"]==application
    for sample in data["samples"]:
        costs=sample["vm"]
        assert len(costs)==src.count("#[test]")+(87 if application else 0)
        assert sum(name.startswith("cairo_level_tests::") for name in costs)==(87 if application else 0)
    return bench.verify(data)


def small(label,control,src):
    run=read(label)
    aa=read(control)
    assert not typed(aa,src)
    assert aa["revisions"]=={k:run["revisions"]["A"] for k in "AB"}
    assert aa["samples"][0]==run["samples"][0]
    changes=typed(run,src)
    for field in sorted({k for _,k,_,_ in changes}):
        delta=[y-x for n,k,x,y in changes if k==field]
        print(label,field,sum(d<0 for d in delta),"down",sum(d>0 for d in delta),"up")
    for name in run["samples"][0]["vm"]:
        if name.endswith("_96"):
            print(name,*(s["vm"][name] for s in run["samples"][:2]))
    return run,changes


def costs(label,commit):
    one,changes=small(label+"one","control",cases.source())
    assert one==read(label+"two")
    assert [one["revisions"][a]["commit"] for a in "AB"]==[A,commit]
    assert all(y<x for _,_,x,y in changes)
    for field,n in (("steps",90),("holes",79),("gas",90),("builtin.range_check_builtin",44)):
        assert sum(k==field for _,k,_,_ in changes)==n
    for name,steps,gas in (("paid",(8289,7425),(886980,794680)),
                           ("settle",(7805,7109),(976350,742590)),
                           ("invoices",(5832,4968),(622950,530650)),
                           ("actions",(5020,4324),(686570,452810))):
        key="cases::cases::"+name+"_96"
        assert (key,"steps",*steps) in changes and (key,"gas",*gas) in changes
    suite=read(label+"core")
    assert suite["revisions"]==one["revisions"]
    assert not core.review(suite)
    assert suite["abba"][0]==read("../commerce/core")["abba"][1]
    return one["revisions"]


def checkpoint(label,pins,rebuild):
    data=read(label+"gas")
    assert data["revisions"]=={
        a:{("tool" if k=="binary" else k):v for k,v in p.items()} for a,p in pins.items()}
    assert data["fixture"]=="70a0c7bb389add07dca3b2a1c29289ca4ce8667dc1046d98fb0b8eb0b84052ef"
    for key in ("diagnostic","successful"):
        rows=data[key]
        assert "".join(r["arm"] for r in rows)=="ABBA"
        assert rows[0]==rows[3] and rows[1]==rows[2]
    for i in (0,1):
        changed=bool(label and i)
        assert data["diagnostic"][i]["gas"]==[3930,27470,103000 if changed else 105800]
        expected=(54500,515,3) if changed else (57300,537,5)
        assert data["successful"][i]["counters"]==dict(
            gas=expected[0],steps=expected[1],holes=expected[2],range_check_builtin=44)
    if rebuild:
        assert gas.measure("serde" if label else "serde-fields")==data


def artifacts(label,pins,rebuild):
    sizes=read(label+"sizes")
    if rebuild:
        trees=dict(before="commerce",after="elisionrun/"+("serde" if label else "serde-fields"))
        assert emit.compile_all(trees=trees)==sizes
    for i,arm in enumerate(("before","after")):
        sample=sizes[arm]
        assert sample["pin"]=={k:v for k,v in pins["AB"[i]].items() if k!="binary"}
        for name,words,pops,calls in (("invoices",(259,239),4,1),("actions",(409,393),6,1),
                                     ("settlement",(1317,1281),12,2)):
            row=sample[name]
            assert row["source"]==sha(emit.source(name))
            assert (row["pops"],row["calls"],row["words"])==(pops,0 if i else calls,words[i])
            if name!="settlement":
                for ext in ("casm","sierra"):
                    assert row[ext]==bench.digest(HERE/f"{name}_{arm}.{ext}")


def main(rebuild):
    assert read("pilot/one")["samples"]==read("one")["samples"]
    rejected=(HERE/"pilot/rejected.txt").read_text()
    assert gas.PATTERN.findall(rejected)==[("3930","27470","103000")]
    assert rejected.endswith("Error: test result: FAILED. 86 passed; 1 failed; 0 ignored\n")
    for label,commit in (("pilot/",P),("",B)):
        pins=costs(label,commit)
        checkpoint(label,pins,rebuild)
        artifacts(label,pins,rebuild)
    broad=read("language")
    assert broad["revisions"]==pins
    assert broad["samples"][0]["vm"]==read("../commerce/language-one")["samples"][1]["vm"]
    assert not typed(broad,examples.source(),True)
    more,changes=small("widths","widths-control",widefields.source())
    assert more["revisions"]==pins
    assert all(y<x for n,k,x,y in changes)
    assert sum(k=="steps" for _,k,_,_ in changes)==14
    assert sum(k=="gas" for _,k,_,_ in changes)==14
    assert not any("nested" in name for name,_,_,_ in changes)
    verify.check()


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    args=argparse.ArgumentParser()
    args.add_argument("--rebuild",action="store_true")
    main(args.parse_args().rebuild)
