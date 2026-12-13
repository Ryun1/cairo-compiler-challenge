"""Compare composed releases with isolated experiments at all shared endpoints."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite, core, PIN

NEW="24b7d3c6cef2881507b0c02efb104be3ad9a4c8a"
SUITES={
    "app":("language/examples.py",146),
    "decode":("serde/cases.py",104),
    "params":("signedparams/regions.py",262),
    "tail":("signedtail/fixtures.py",352),
    "totals":("regions/signedtotals/fixtures.py",119),
    "wide":("wideproduct/fixtures.py",221),
    "mul":("signedmul/fixtures.py",287),
    "indexed":("regions/indexsum/fixtures.py",101),
}


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    ref=read("app-one")
    pins=ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[PIN,NEW]
    for name,(script,count) in SUITES.items():
        data,changes=suite(HERE,name,script,count,pins,ref["machine"])
        if name in ("app","wide","indexed"):
            assert not changes
            continue
        other={"mul":"signedtail/mul-one","decode":"serde/one","tail":"signedtail/one","params":"signedparams/one",
               "totals":"regions/signedtotals/fixtures_one"}[name]
        single=read("../"+other)
        assert data["source"]==single["source"]
        for side in (0,1):
            a,b=data["samples"][side]["vm"],single["samples"][side]["vm"]
            assert a.keys()==b.keys()
            different=[(k,a[k],b[k]) for k in a if a[k]!=b[k]]
            assert not different,(name,side,different[:1])
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==ref["machine"]
    assert not core.review(lib)


if __name__=="__main__":
    main()
