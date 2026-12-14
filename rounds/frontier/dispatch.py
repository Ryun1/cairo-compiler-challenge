"""Reapply the unchanged cast and transient-array workloads to the integrated compiler."""
import json
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"castpaths"))
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK,digest

VERSIONS=dict(A="c3f906e732490ca24d428932a6f84f23cef27417",
              B="a34e53e08846f0c69c2657983905ac0af464baf0")


def read(f):
    return json.loads(f.read_text())


def replay(key,output=None):
    assert key in ("castpaths","arrayproof")
    src=HERE.parent/key
    module=runpy.run_path(str(src/"run.py"))
    scope=module["main"].__globals__
    scope.update(TREES=dict(A=WORK/"confluence",B=WORK/"frontier"),PINS=VERSIONS)
    if output:
        module["main"](output)
        return
    data=read(HERE/(key+".json"))
    module["review"](data)
    direct=read(src/"results.json")
    pins=read(HERE/"app-one.json")
    assert data["machine"]==direct["machine"]==pins["machine"]
    assert data["revisions"]==pins["revisions"]
    for k,name in (("A","confluence"),("B","frontier")):
        metadata=read(HERE.parent/name/"link.json")
        assert all(metadata["compiler"]["libs"][lib]==v for lib,v in data["libraries"][k].items())
    assert data["samples"]["A"]==read(HERE.parent/"confluence"/(key+".json"))["samples"]["B"]
    from measure import diff
    delta=list(diff(direct["samples"]["B"]["vm"],data["samples"]["B"]["vm"]))
    print(key,"counter changes vs isolated",len(delta),sum(y>x for _,_,x,y in delta))
    for n,k,x,y in delta:
        if y>x:
            print(n,k,x,y)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    if len(sys.argv)>1:
        replay(sys.argv[1],Path(sys.argv[2]))
    else:
        for key in ("castpaths","arrayproof"):
            replay(key)
