"""Check integrated compiler results with direct links to the earlier and isolated builds."""
from collections import Counter
from contextlib import chdir
import runpy
import sys

# The prior validator resolves the evidence directory through the local launcher.
import link
from link import HERE
from measure import diff,verify

previous=runpy.run_path(str(HERE.parent/"zenith/review.py"))
assert previous["HERE"]==HERE
read=previous["read"]
count=previous["count"]
suite=previous["suite"]
common=previous["common"]|{k:v[:2] for k,v in previous["new"].items()}
previous=previous["previous"]
new={
    "balances":("balanceplan/fixtures.py",405,"balanceform/one"),
    "siblings":("loopfamily/fixtures.py",231,"loopfamily/one"),
    "tables":("rematerialize/fixtures.py",120,"rematerialize/one"),
    "inline":("regions/linerates/fixtures.py",145,"regions/linerates/one"),
    "ratio":("regions/fullratio/fixtures.py",120,"regions/fullratio/one"),
    "scale":("regions/pricescales/fixtures.py",200,"regions/pricescales/one"),
}


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    app=read("app-one")
    pins,machine=app["revisions"],app["machine"]
    assert pins["A"]==read("../zenith/app-one")["revisions"]["B"]
    assert pins["A"]["commit"]=="077c9d25b74e223da48ee043f0045641bb8dd9e6"
    assert pins["B"]["commit"]==link.PIN
    if "--suites" not in sys.argv:
        previous["boundary"](pins,machine)
        for n in ("scaling","staking","classes","signature"):
            before,after=(read(prefix+n+"-one") for prefix in ("../zenith/",""))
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
            ref=read("../"+(isolated[0] if isolated else "zenith/"+name+"-one"))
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
    assert lib["abba"][0]==read("../zenith/core")["abba"][1]
    print("core",count(previous["core"].review(lib)))


if __name__=="__main__":
    check()
