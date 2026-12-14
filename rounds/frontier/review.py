"""Validate source, compiler and driver continuity across the combined build."""
from collections import Counter
from contextlib import chdir
import json
from pathlib import Path
import runpy
import sys

import link
from link import HERE,consumers
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core
from measure import digest,verify,diff
import classes,signature,scaling

assembly=runpy.run_path(str(HERE.parent/"assembly/review.py"))
prior={**assembly["BASE"]["SUITES"],**assembly["MORE"],"order":("order/fixtures.py",1112),"payments":("envelope/fixtures.py",1066),
       "helpers":("lateinline/work.py",991),
       "drift":("drift/fixtures.py",579),"converted":("converted/fixtures.py",420),
       "joins":("signedjoins/fixtures.py",185),"raw":("signed/fixtures.py",318)}
extra={"mixed":("crest/fixtures.py",1551),"prices":("rebalance/fixtures.py",1159)}
keys=("steps","gas","holes","builtin.range_check_builtin")


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def count(d):
    return Counter((k,y>x) for _,k,x,y in d)


def app_totals(tag,a,b):
    for prefix in ("cairo_level_tests::","cases::"):
        sub=[{n:v for n,v in row.items() if n.startswith(prefix)} for row in (a,b)]
        print(tag,prefix,count(diff(*sub)))
        for field in keys:
            print(field,*[sum(v.get(field,0) for v in arm.values()) for arm in sub])


def boundary(pins,machine):
    meta=read("link")
    assert meta["machine"]==machine and meta["source"]==digest(Path(consumers.__file__))
    assert meta["launcher"]==digest(Path(link.__file__))
    assert all(meta["compiler"][k]==v for k,v in pins["B"].items())
    for name in ("classes","signature","scaling"):
        first=read(name+"-one")
        earlier=read("../confluence/"+name+"-one")
        assert first==read(name+"-two")
        assert first["machine"]==earlier["machine"]==machine
        assert first["revisions"]["A"]==earlier["revisions"]["A"]
        assert all(first["revisions"]["B"][k]==pins["B"][k] for k in ("commit","tree","cargo_lock"))
        if name=="scaling":
            assert all(first[k]==earlier[k] for k in ("workload","upstream"))
            assert first["revisions"]["B"]==pins["B"] and first["samples"][0]==earlier["samples"][0]
            verify(first)
            for arm in first["samples"][:2]:
                vm=arm["vm"]
                assert len(vm)==len(scaling.COUNTS)*len(scaling.OPS)
                series=[vm[f"cairo_level_tests::scaling::transfer_{n}"] for n in scaling.COUNTS]
                slope=scaling.slopes(series)
                assert [slope["syscall."+k] for k in ("CallContract","EmitEvent","StorageRead","StorageWrite")]==[1,1,4,4]
                print("transfer",arm["arm"],slope)
                reads=[vm[f"cairo_level_tests::scaling::read_{n}"] for n in scaling.COUNTS]
                assert all(row["syscall.StorageRead"]-reads[0]["syscall.StorageRead"]==2*n
                           for n,row in zip(scaling.COUNTS,reads))
            print("scaling vs confluence",count(diff(earlier["samples"][1]["vm"],first["samples"][1]["vm"])))
            continue
        assert meta[name]["binary"]==first["revisions"]["B"]["driver"]
        assert meta[name]["driver"]==digest(HERE.parent/"flow"/(name+".rs"))
        assert first["inputs"]==earlier["inputs"]
        if name=="classes":
            assert first["samples"][0]==earlier["samples"][0]
            classes.review(first)
            for k,c in first["samples"][1]["classes"].items():
                print(k,"vs confluence",earlier["samples"][1]["classes"][k]["bytecode"],c["bytecode"])
        else:
            for mode in signature.MODES:
                assert first[mode][0]==earlier[mode][0]
                for arm in first[mode][:2]:
                    [row]=[v for n,v in arm["vm"].items() if "::validate_" in n]
                    assert row.get("syscall.Sha256ProcessBlock",0)==(4524 if mode=="sha256" else 0)
                print(mode,"vs confluence",count(diff(earlier[mode][1]["vm"],first[mode][1]["vm"])))
            signature.review(first)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    app=read("app-one")
    pins,machine=app["revisions"],app["machine"]
    assert pins["A"]==read("../confluence/app-one")["revisions"]["B"]
    assert pins["A"]["commit"]=="c3f906e732490ca24d428932a6f84f23cef27417" and pins["B"]["commit"]==link.PIN
    if "--suites" not in sys.argv:
        boundary(pins,machine)
    if "--boundary" in sys.argv:
        return
    for group in (prior,extra):
        totals=Counter()
        cumulative=Counter()
        for name,(src,n) in group.items():
            with chdir((HERE.parent/src).parent):
                row,delta=suite(HERE,name,src,n,pins,machine)
            totals.update(count(delta))
            ref=read("../confluence/"+name+"-one") if group is prior else read("../"+src.split("/")[0]+"/one")
            idx=int(group is prior)
            assert row["source"]==ref["source"] and row["machine"]==ref["machine"]
            if group is prior:
                assert row["revisions"]["A"]==ref["revisions"]["AB"[idx]]
            a,b=(x["vm"] for x in row["samples"][:2])
            if group is prior:
                assert a==ref["samples"][idx]["vm"]
            if group is prior:
                original=read("../certified/app-one")["samples"][0]["vm"] if name=="app" else ref["samples"][0]["vm"]
                if name!="app":
                    cumulative.update(count(diff(original,b)))
                if name=="app":
                    app_totals("marginal",a,b)
                    app_totals("cumulative",original,b)
            else:
                print(name,"vs isolated",count(diff(ref["samples"][1]["vm"],b)))
        print("suites",len(group),sum(n for _,n in group.values()),totals)
        if cumulative:
            print("vs certified excluding app",cumulative)
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    assert lib["abba"][0]==read("../confluence/core")["abba"][1]
    print("core",count(core.review(lib)))


if __name__=="__main__":
    main()
