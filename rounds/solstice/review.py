"""Check integrated compiler results with direct links to the earlier and isolated builds."""
from collections import Counter
from contextlib import chdir
import runpy
import sys

# The prior validator resolves the evidence directory through the local launcher.
import link
from link import HERE
from measure import diff,verify

previous=runpy.run_path(str(HERE.parent/"meridian/review.py"))
assert previous["HERE"]==HERE
read=previous["read"]
count=previous["count"]
suite=previous["suite"]
common=previous["prior"]|previous["extra"]
new={
    "chain":("charges/fixtures.py",133,"charges/one"),
    "words":("regions/wordprices/fixtures.py",78,"regions/wordprices/one"),
    "commission":("regions/commission/fixtures.py",172,"regions/commission/one"),
    "positive":("translated/unsigned.py",1430,"guardtails/plus-one"),
    "negative":("translated/signed.py",1437,"guardtails/minus-one"),
    "constructor":("guardtails/fixtures.py",368,"guardtails/one"),
}


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    app=read("app-one")
    pins,machine=app["revisions"],app["machine"]
    assert pins["A"]==read("../meridian/app-one")["revisions"]["B"]
    assert pins["A"]["commit"]=="482fea4d1d22856919776b4846aa75bc0b1a82f9"
    assert pins["B"]["commit"]==link.PIN
    if "--suites" not in sys.argv:
        previous["boundary"](pins,machine)
        for n in ("scaling","staking","classes","signature"):
            before,after=(read(prefix+n+"-one") for prefix in ("../meridian/",""))
            if n=="classes":
                for k,x in before["samples"][1]["classes"].items():
                    y=after["samples"][1]["classes"][k]
                    assert x["abi"]==y["abi"]
                    print("class",k,x["bytecode"],y["bytecode"])
            elif n=="signature":
                for mode in previous["signature"].MODES:
                    print(mode,count(diff(before[mode][1]["vm"],after[mode][1]["vm"])))
            elif n=="staking":
                assert before["sources"]==after["sources"] and before["samples"][0]==after["samples"][0]
                for field in ("bytes","lines","statements","casm"):
                    print(n,field,before["samples"][1][field],after["samples"][1][field])
            else:
                print(n,count(diff(before["samples"][1]["vm"],after["samples"][1]["vm"])))
    if "--boundary" in sys.argv:
        return
    same=read("control")
    assert same["machine"]==machine and same["source"]==app["source"]
    assert not verify(same) and same["samples"][0]==app["samples"][0]
    assert same["revisions"]["A"]==same["revisions"]["B"]==pins["A"]
    for group in (common,new):
        changes=Counter()
        for name,(src,size,*isolated) in group.items():
            with chdir((HERE.parent/src).parent):
                row,delta=suite(HERE,name,src,size,pins,machine)
            changes.update(count(delta))
            a,b=(s["vm"] for s in row["samples"][:2])
            ref=read("../"+(isolated[0] if isolated else "meridian/"+name+"-one"))
            assert row["source"]==ref["source"] and ref["machine"]==machine
            if isolated:
                print(name,"vs isolated",count(diff(ref["samples"][1]["vm"],b)))
            else:
                assert ref["revisions"]["B"]==pins["A"] and a==ref["samples"][1]["vm"]
            if name=="app":
                previous["app_totals"]("marginal",a,b)
                previous["app_totals"]("cumulative",read("../certified/app-one")["samples"][0]["vm"],b)
        print("suites",len(group),sum(x[1] for x in group.values()),changes)
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    assert lib["abba"][0]==read("../meridian/core")["abba"][1]
    print("core",count(previous["core"].review(lib)))


if __name__=="__main__":
    check()
