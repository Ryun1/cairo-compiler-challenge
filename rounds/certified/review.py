"""Retest integrated resources on the same source and pinned release dependencies."""
from collections import Counter
from contextlib import chdir
from pathlib import Path
import json
import runpy
import sys

import link
from link import HERE, consumers
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import EARLY, suite, core
from measure import digest,verify
import classes,signature,scaling

PRE=runpy.run_path(str(HERE.parent/"assembly/review.py"))
SUITES={**PRE["BASE"]["SUITES"],**PRE["MORE"],
        "drift":("drift/fixtures.py",579),"converted":("converted/fixtures.py",420),
        "joins":("signedjoins/fixtures.py",185),"raw":("signed/fixtures.py",318)}
FIELDS=("steps","gas","holes","builtin.range_check_builtin")


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def boundary():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    app=read("app-one")
    pins,machine=app["revisions"],app["machine"]
    assert [pins[k]["commit"] for k in "AB"]==[EARLY,link.PIN]
    assert pins["A"]==read("../spectrum/earlier-language-one")["revisions"]["A"]
    libs=read("link")
    assert libs["machine"]==machine and libs["source"]==digest(Path(consumers.__file__))
    assert libs["launcher"]==digest(Path(link.__file__))
    assert all(libs["compiler"][k]==v for k,v in pins["B"].items())
    for name in ("classes","signature","scaling"):
        first=read(name+"-one")
        earlier=read("../assembly/"+name+"-one")
        assert first==read(name+"-two")
        assert first["machine"]==earlier["machine"]==machine
        assert first["revisions"]["A"]==earlier["revisions"]["A"]
        assert all(first["revisions"]["B"][k]==pins["B"][k] for k in ("commit","tree","cargo_lock"))
        if name=="scaling":
            assert first["revisions"]==pins
            assert all(first[k]==earlier[k] for k in ("workload","upstream","samples"))
            verify(first)
            for arm in first["samples"][:2]:
                print("transfer",arm["arm"],scaling.slopes([arm["vm"][f"cairo_level_tests::scaling::transfer_{n}"] for n in scaling.COUNTS]))
            continue
        assert libs[name]["binary"]==first["revisions"]["B"]["driver"]
        assert libs[name]["driver"]==digest(HERE.parent/"flow"/(name+".rs"))
        assert first["inputs"]==earlier["inputs"]
        if name=="classes":
            assert first["samples"][0]==earlier["samples"][0]
            classes.review(first)
        else:
            for mode in signature.MODES:
                assert first[mode][0]==earlier[mode][0]
                for arm in first[mode][:2]:
                    [validation]=[v for n,v in arm["vm"].items() if "::validate_" in n]
                    assert validation.get("syscall.Sha256ProcessBlock",0)==(4524 if mode=="sha256" else 0)
            signature.review(first)
    return pins,machine


def group(tag,a,b):
    assert a.keys()==b.keys()
    print(tag,len(a))
    for field in FIELDS:
        x,y=([d[k].get(field,0) for k in a] for d in (a,b))
        print(field,sum(x),sum(y),sum(i>j for i,j in zip(x,y)),sum(i<j for i,j in zip(x,y)))


def main():
    pins,machine=boundary()
    totals=Counter()
    for name,(src,n) in SUITES.items():
        with chdir((HERE.parent/src).parent):
            row,delta=suite(HERE,name,src,n,pins,machine)
        a,b=(x["vm"] for x in row["samples"][:2])
        if name in PRE["BASE"]["SUITES"] or name in PRE["MORE"]:
            earlier=read("../assembly/"+name+"-one")
            assert earlier["source"]==row["source"]
            prev=earlier["samples"][1]["vm"]
            print("changed since assembly",len([k for k in b if prev[k]!=b[k]]))
        if name=="app":
            assert a==read("../spectrum/earlier-language-one")["samples"][0]["vm"]
            for prefix in ("cases::","cairo_level_tests::"):
                group(prefix,*({k:v for k,v in d.items() if k.startswith(prefix)} for d in (a,b)))
        totals.update((k,y>x) for _,k,x,y in delta)
    print("suites",len(SUITES),sum(n for _,n in SUITES.values()),totals)
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--boundary" in sys.argv:
        boundary()
    else:
        main()
