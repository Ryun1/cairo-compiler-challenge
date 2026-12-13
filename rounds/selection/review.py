"""Check the integrated release against focused graphs and the first joint release."""
from pathlib import Path
import json
import hashlib
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import verify
import classes
import core
import signature


def get(n):
    return json.loads((HERE/(n+".json")).read_text())


def check(label,data):
    pins=get("language-one")["revisions"]
    assert pins["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert pins["B"]["commit"]=="7778a7e5cd35ddd872431785164429f0a9b59a9e"
    assert data["machine"]==get("language-one")["machine"]
    for k in "AB":
        for key in ("commit","tree","cargo_lock"):
            assert data["revisions"][k][key]==pins[k][key]
    if label in ("sig","language","classes","core"):
        first=get("../integration/"+dict(sig="first",language="one").get(label,label))
        omit=lambda x:{k:v for k,v in x.items() if k!="revisions"}
        assert omit(data)==omit(first)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for label in ("products","wide","sig","language"):
        data=get(label+"-one")
        assert data==get(label+"-two")
        check(label,data)
        if label=="sig":
            signature.review(data)
            continue
        if label in ("products","wide"):
            name={"products":"elision/products/bench_products.py","wide":"regions/wide/fixtures.py"}[label]
            code=subprocess.check_output([sys.executable,"-c",
                "import runpy,sys;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",HERE.parent/name])
            assert hashlib.sha256(code).hexdigest()==data["source"]
        assert len(data["samples"][0]["vm"])==dict(products=49,wide=82,language=146)[label]
        changes=verify(data)
        assert all(y<x for n,k,x,y in changes if k=="gas")
        if label=="products":
            assert ("cases::cases::invoice_96","steps",17784,3393) in changes
        if label=="wide":
            assert ("cases::cases::success_tree","builtin.range_check_builtin",360,24) in changes
        print(label,"adverse movements")
        for row in changes:
            if row[3]>row[2]:
                print(*row)
    for label,fn in (("core",core.review),("classes",classes.review)):
        data=get(label)
        check(label,data)
        fn(data)


if __name__=="__main__":
    main()
