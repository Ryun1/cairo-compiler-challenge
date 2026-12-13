"""Validate the early screen, final interleaved measurements and caller outcomes."""
import json
import runpy
import sys
from pathlib import Path

import link
from link import HERE, consumers
sys.path.insert(0,str(HERE.parent/"lateinline"))
helper=runpy.run_path(str(HERE.parent/"lateinline/review.py"))
from measure import diff,digest
import signature
review_classes=runpy.run_path(str(HERE.parent/"flow/classes.py"))["review"]


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def boundary():
    one=read("one")
    trial=read("early")
    assert trial["machine"]==one["machine"]
    assert trial["base"]==one["revisions"]["A"]["commit"]==helper["EARLY"]
    assert trial["generator"]==digest(HERE.parent/"lateinline/work.py")
    assert trial["src"]==one["source"]
    assert trial["patch"]==digest(HERE/"early.patch")
    a,b=(trial["arms"][k] for k in "AB")
    assert a["binary"]==one["revisions"]["A"]["binary"]
    assert a["tests"]==one["samples"][0]["vm"]
    delta=list(diff(a["tests"],b["tests"]))
    assert sum(k=="gas" and y>x for _,k,x,y in delta)==102
    assert sum(k=="gas" and y<x for _,k,x,y in delta)==256
    assert ("cases::cases::account_256","steps",17194,18730) in delta
    if "--screen" in sys.argv:
        return
    pins=read("link")
    assert pins["source"]==digest(Path(consumers.__file__))
    assert pins["launcher"]==digest(Path(link.__file__))
    assert all(pins["compiler"][k]==v for k,v in one["revisions"]["B"].items())
    for name in ("classes","signature"):
        new=read(name+"-one")
        ref=read("../certified/"+name+"-one")
        assert new==read(name+"-two")
        assert ref["machine"]==one["machine"]==new["machine"]==pins["machine"]
        assert new["inputs"]==ref["inputs"]
        assert new["revisions"]["A"]==ref["revisions"]["A"]
        assert new["revisions"]["B"]["driver"]==pins[name]["binary"]
        assert pins[name]["driver"]==digest(HERE.parent/"flow"/(name+".rs"))
        for k in ("commit","tree","cargo_lock"):
            assert new["revisions"]["B"][k]==one["revisions"]["B"][k]
        if name=="classes":
            review_classes(new)
            assert new["samples"][0]==ref["samples"][0]
            for key,obj in new["samples"][1]["classes"].items():
                print(key,"vs certified",ref["samples"][1]["classes"][key]["bytecode"],obj["bytecode"])
        else:
            signature.review(new)
            for k in signature.MODES:
                assert new[k][0]==ref[k][0]
                delta=list(diff(ref[k][1]["vm"],new[k][1]["vm"]))
                print(k,"vs certified",len(delta),sum(y>x for _,_,x,y in delta))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    boundary()
    if "--screen" not in sys.argv:
        comparisons=helper["review"](HERE,{"certified":helper["EARLY"],"deadmath":link.PIN},"--contracts" in sys.argv)
        if comparisons:
            delta=comparisons[""]
            assert sum(k=="steps" and y<x for _,k,x,y in delta)==358
            assert ("cases::cases::account_256","steps",17194,16682) in delta
            assert not any(y>x and k in {"steps","gas"} for _,k,x,y in delta)
