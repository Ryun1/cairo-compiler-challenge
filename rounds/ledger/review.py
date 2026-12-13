"""Validate the merged compiler and account for all adverse movements."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess
import sys

import snapshots
from measure import verify
import classes
import core
import signature

HERE = Path(__file__).resolve().parent
SUITES = {
    "language": (146, "language/examples.py"),
    "products": (49, "elision/products/bench_products.py"),
    "balances": (11, None),
    "transfers": (44, "balances/loops/examples.py"),
    "u256": (56, "regions/u256/fixtures.py"),
}


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def pins(data, base):
    assert data["machine"]==base["machine"]
    for arm in ("A","B"):
        for key in ("commit","tree","cargo_lock"):
            assert data["revisions"][arm][key]==base["revisions"][arm][key]


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    snapshots.verify()
    base=load("language-one")
    assert base["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert base["revisions"]["B"]["commit"]=="31eece53498ceca9814ea5f98a375a0867cd923b"
    for key,(count,src) in SUITES.items():
        d=load(key+"-one")
        assert d==load(key+"-two")
        pins(d,base)
        assert d["revisions"]==base["revisions"]
        if src:
            rendered=subprocess.check_output([sys.executable,"-c",
                "import runpy,sys;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",
                HERE.parent/src])
            assert hashlib.sha256(rendered).hexdigest()==d["source"]
        else:
            first=load("../balances/one")
            for item in ("source","erc20","project"):
                assert d[item]==first[item]
        rows=d["samples"]
        assert len(rows[0]["vm"])==count
        changes=verify(d)
        assert all(y<x for n,k,x,y in changes if k=="gas")
        if key=="language":
            assert all(y<x for n,k,x,y in changes)
            assert ("cairo_level_tests::erc20_test::test_erc20_transfer","steps",350,307) in changes
            for prefix in ("cases::","cairo_level_tests::"):
                for r in rows[:2]:
                    tests=[v for n,v in r["vm"].items() if n.startswith(prefix)]
                    print(prefix,len(tests),r["arm"],*[sum(t.get(k,0) for t in tests)
                          for k in ("steps","holes","gas","builtin.range_check_builtin")])
        if key=="products":
            assert ("cases::cases::invoice_96","steps",17784,2829) in changes
        if key=="u256":
            assert ("cases::cases::full_carry_linear_15","steps",2678,766) in changes
        print(key,Counter((k,y>x) for n,k,x,y in changes))
        for n,k,x,y in changes:
            if y>x:
                assert k=="holes" or key=="u256" and "::early_" in n
                print("increase",n,k,x,y)
    sig=load("sig-one")
    assert sig==load("sig-two")
    pins(sig,base)
    signature.review(sig)
    artifacts=load("classes")
    pins(artifacts,base)
    classes.review(artifacts)
    lib=load("core")
    pins(lib,base)
    print("core",Counter((k,y>x) for n,k,x,y in core.review(lib)))


if __name__=="__main__":
    main()
