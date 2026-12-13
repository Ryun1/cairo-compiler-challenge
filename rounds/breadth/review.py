"""Compare repeated release images and identify interactions with previous rounds."""
from collections import Counter
from contextlib import chdir
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,PIN

NEW="bd1ebd09c6b0263c1c6f0c54b7697c450038b7fc"
SUITES={
    "app":("language/examples.py",146),
    "stream":("bytestream/cases.py",116),
    "byte":("bytechunks/cases.py",226),
    "multi":("regions/multitotal/fixtures.py",70),
    "effects":("regions/multitotal/effects.py",14),
    "decode":("serde/cases.py",104),
    "params":("signedparams/regions.py",262),
    "tail":("signedtail/fixtures.py",352),
    "returns":("signedreturn/fixtures.py",294),
    "totals":("regions/signedtotals/fixtures.py",119),
    "wide":("wideproduct/fixtures.py",221),
    "mul":("signedmul/fixtures.py",287),
    "indexed":("regions/indexsum/fixtures.py",101),
    "signed":("relation/fixtures.py",564),
    "unsigned":("relations/fixtures.py",45),
}


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    ref=read("app-one")
    p,m=ref["revisions"],ref["machine"]
    assert [p[arm]["commit"] for arm in "AB"]==[PIN,NEW]
    for name,(source,count) in SUITES.items():
        with chdir((HERE.parent/source).parent):
            data,d=suite(HERE,name,source,count,p,m)
        a,b=[r["vm"] for r in data["samples"][:2]]
        if name in ("wide","indexed","unsigned"):
            assert not d
        if name in ("decode","tail","mul","app","params","totals","wide","indexed"):
            earlier=read("../contextual/"+name+"-one")
            assert earlier["revisions"]["A"]==p["A"] and earlier["samples"][0]["vm"]==a
            if name in ("decode","tail","mul","wide","indexed"):
                assert earlier["samples"][1]["vm"]==b
        if name in ("params","returns","signed"):
            prefix="" if name=="signed" else name+"-"
            prev=read("../relation/"+prefix+"one")
            assert prev["source"]==data["source"]
            delta=[n for n in b if b[n]!=prev["samples"][1]["vm"][n]]
            print("vs signed relations",len(delta),delta[:2])
        if name=="app":
            for prefix in ("cases::","cairo_level_tests::"):
                print(prefix,*[sum(r.get(k,0) for n,r in x.items() if n.startswith(prefix))
                              for k in ("steps","gas","holes","builtin.range_check_builtin") for x in (a,b)])
            assert all(y<x or n.endswith("test_keccak_byte_array") for n,k,x,y in d)
    lib=read("core")
    assert lib["revisions"]==p and lib["machine"]==m
    print("core",Counter((key,y>x) for _,key,x,y in core.review(lib)))


if __name__=="__main__":
    main()
