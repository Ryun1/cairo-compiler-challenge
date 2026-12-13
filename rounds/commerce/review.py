"""Review execution and serialized artifacts separately from the stress corpus."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import consumer
from measure import verify
import classes
import core
import signature
import scaling

HERE=Path(__file__).resolve().parent
SUITES={"language":(146,"language/examples.py"),"products":(49,"elision/products/bench_products.py"),
        "debits":(69,"regions/debits/fixtures.py"),"converted":(420,"converted/fixtures.py"),
        "transfers":(130,"regions/transfers/fixtures.py"),"decoding":(53,"decoding/cases.py")}


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    base=read("language-one")
    pins=base["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[
        "f8bc09b8fd32a6452fe9d41485df1f833f7223a9","dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91"]
    def pinned(d):
        assert d["machine"]==base["machine"]
        for k in "AB":
            for key in ("commit","tree","cargo_lock"):
                assert pins[k][key]==d["revisions"][k][key]
    for key,(count,script) in SUITES.items():
        d=read(key+"-one")
        assert d==read(key+"-two")
        pinned(d)
        assert d["revisions"]==pins and d["application"]==(key=="language")
        src=subprocess.check_output([sys.executable,"-c",
            "import sys,runpy;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",
            HERE.parent/script])
        assert d["source"]==hashlib.sha256(src).hexdigest()
        assert len(d["samples"][0]["vm"])==count
        changes=verify(d)
        print(key,Counter((k,y>x) for _,k,x,y in changes))
        if key=="language":
            assert {n for n,k,x,y in changes if y>x}=={
                "cases::cases::batch_transfer_0","cases::cases::records_0","cases::cases::nonzero_flag"}
            for prefix in ("cases::","cairo_level_tests::"):
                for sample in d["samples"][:2]:
                    rows=[r for name,r in sample["vm"].items() if name.startswith(prefix)]
                    print(prefix,sample["arm"],len(rows),*[sum(r.get(k,0) for r in rows)
                          for k in ("steps","holes","gas","builtin.range_check_builtin")])
        if key=="converted":
            assert Counter((n.split("_")[-1],y-x) for n,k,x,y in changes if k=="gas" and y>x)=={
                ("2",200):60,("3",100):60}
        for k in ("steps","gas"):
            print(k,max(((y-x,n,x,y) for n,t,x,y in changes if t==k and y>x),default=None))
    lib=read("core")
    pinned(lib)
    assert lib["revisions"]==pins
    print("core",Counter((k,y>x) for n,k,x,y in core.review(lib)))
    calls=read("one-scaling")
    assert calls==read("two-scaling")
    pinned(calls)
    verify(calls)
    assert calls["workload"]==hashlib.sha256(scaling.source().encode()).hexdigest()
    prev=read("../pipeline/first-scaling")
    assert all(calls[k]==prev[k] for k in ("workload","upstream","samples"))
    artifacts=read("classes")
    pinned(artifacts)
    classes.review(artifacts)
    sig=read("sig-one")
    assert sig==read("sig-two")
    pinned(sig)
    signature.review(sig)
    scarb=read("consumer")
    pinned(scarb)
    consumer.review(scarb)
    for k in "AB":
        rows=[s for s in scarb["samples"] if s["arm"]==k]
        sizes={t:v for t,v in rows[0]["metrics"].items() if t.endswith(".bytes")}
        assert len(sizes)==8
        for key,value in sizes.items():
            assert value==sizes[key.replace(".1t.",".4t.")]
            assert all(s["metrics"][key]==value for s in rows)
        print(k,sizes)


if __name__=="__main__":
    check()
