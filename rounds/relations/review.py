"""Replay a focused ABBA and A/A alongside the independent application gates."""
import json
from pathlib import Path
import subprocess
import sys

import fixtures
import classes
import core
from measure import verify


def review(folder, cases, a,b, count, proof, gains, adverse):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    def read(name):
        return json.loads((folder/(name+".json")).read_text())
    control, samples, lang, lib, contracts = map(read,("control","fixtures","one","core","classes"))
    pins=samples["revisions"]
    assert samples==read("repeat") and lang==read("two")
    assert pins==lang["revisions"]==lib["revisions"]
    assert all(x["machine"]==samples["machine"] for x in (control,lang,lib,contracts))
    assert control["revisions"]["A"]==control["revisions"]["B"]==pins["A"]
    assert not verify(control) and control["samples"][0]==samples["samples"][0]
    for k,commit in zip("AB",(a,b)):
        assert pins[k]["commit"]==contracts["revisions"][k]["commit"]==commit
        assert pins[k]["tree"]==contracts["revisions"][k]["tree"]
    for row in (control,samples):
        cases.review(row)
    changes = verify(samples)
    assert len(samples["samples"][0]["vm"])==count
    assert tuple(sum(k==m and x>y for n,k,x,y in changes) for m in ("steps","gas","builtin.range_check_builtin"))==gains
    assert {(n.split("::")[-1],k,x,y) for n,k,x,y in changes if y>x}==adverse
    assert not verify(lang)
    assert not core.review(lib)
    classes.review(contracts)
    subprocess.run(["lean","-DwarningAsError=true",folder/proof],check=True)
    subprocess.run([sys.executable,folder.parent/"language/review.py",folder],check=True)
    return changes


if __name__=="__main__":
    changes=review(Path(__file__).resolve().parent,fixtures.bench,
        "fbf9cda8207660f167c57b81429b8d4ded5a5fe5","14110cb39f4d1e1367f665ca29bf8002919a9cd6",
        45,"Relations.lean",(17,33,8),{("test_cancel_u128","holes",145,161),("coefficient_limit","holes",10,11)})
    assert ("cases::cases::test_cancel_u128","steps",434,386) in changes
