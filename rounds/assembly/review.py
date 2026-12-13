"""Reproduce integrated workload, class, ABI, signature and scaling observations."""
from pathlib import Path
import json
from contextlib import chdir
from collections import Counter
import hashlib
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite
from measure import verify,digest
import core,classes,signature,scaling
import consumers

BASE=runpy.run_path(str(HERE.parent/"breadth/review.py"))
NEW=consumers.PIN
MORE={"residual":("residual/fixtures.py",618),"end":("endpoint/fixtures.py",362),
      "product":("linearmul/fixtures.py",535),"filter":("regions/filterpath/fixtures.py",200),
      "fences":("regions/filterpath/effects.py",13)}


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def boundary():
    if not __debug__:
        raise ValueError("Enable assertions")
    ref=read("app-one")
    machine=ref["machine"]
    pins=ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[BASE["NEW"],NEW]
    link=read("link")
    assert link["machine"]==machine and link["source"]==digest(HERE/"consumers.py")
    assert all(link["compiler"][k]==v for k,v in pins["B"].items())
    for tag,previous in [("classes","classes"),("signature","sig-one"),("scaling","one-scaling")]:
        prior=read("../commerce/"+previous)
        data=read(tag+"-one")
        assert data==read(tag+"-two")
        assert data["machine"]==prior["machine"]==machine
        assert data["revisions"]["A"]==prior["revisions"]["A"]
        assert all(data["revisions"]["B"][k]==pins["B"][k] for k in ("commit","tree","cargo_lock"))
        if tag=="scaling":
            assert data["revisions"]["B"]==pins["B"]
            assert data["workload"]==hashlib.sha256(scaling.source().encode()).hexdigest()
            assert all(data[k]==prior[k] for k in ("workload","upstream","samples"))
            verify(data)
            for row in data["samples"][:2]:
                print("transfer",row["arm"],scaling.slopes(
                    [row["vm"][f"cairo_level_tests::scaling::transfer_{n}"] for n in scaling.COUNTS]))
            continue
        assert data["inputs"]==prior["inputs"]
        assert link[tag]["driver"]==digest(HERE.parent/"flow"/(tag+".rs"))
        assert link[tag]["binary"]==data["revisions"]["B"]["driver"]
        if tag=="classes":
            assert data["samples"][0]==prior["samples"][0]
            classes.review(data)
        else:
            for mode in signature.MODES:
                assert data[mode][0]==prior[mode][0]
                for row in data[mode][:2]:
                    [validation]=[v for n,v in row["vm"].items() if "::validate_" in n]
                    assert validation.get("syscall.Sha256ProcessBlock",0)==(4524 if mode=="sha256" else 0)
            signature.review(data)
    return pins,machine


def main():
    pins,machine=boundary()
    for name,(src,n) in {**BASE["SUITES"],**MORE}.items():
        with chdir((HERE.parent/src).parent):
            data,delta=suite(HERE,name,src,n,pins,machine)
        if name in BASE["SUITES"]:
            prev=read("../breadth/"+name+"-one")
            assert prev["revisions"]["B"]==pins["A"]
            assert data["samples"][0]["vm"]==prev["samples"][1]["vm"]
        if name in ("filter","fences"):
            prev=read("../regions/filterpath/"+("fixtures" if name=="filter" else "effects")+"_one")
            assert data["samples"]==prev["samples"]
        if name=="app":
            for prefix in ("cases::","cairo_level_tests::"):
                for row in data["samples"][:2]:
                    cases=[v for k,v in row["vm"].items() if k.startswith(prefix)]
                    print(prefix,row["arm"],len(cases),*[sum(v.get(f,0) for v in cases)
                        for f in ("steps","gas","holes","builtin.range_check_builtin")])
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))


if __name__=="__main__":
    if "--boundary" in sys.argv:
        boundary()
    else:
        main()
