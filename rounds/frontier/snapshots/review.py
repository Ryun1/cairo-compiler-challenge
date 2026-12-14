"""Check behavior of dead materialization at the two distinct u32 boundaries."""
from pathlib import Path
import sys
import json
import hashlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"flow"))
from measure import verify


def read(p):
    return json.loads((HERE/(p+".json")).read_text())


def review():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    app=read("../app-one")
    data=read("one")
    ctrl=read("control")
    assert data==read("two")
    assert ctrl["machine"]==data["machine"]==app["machine"]
    assert ctrl["revisions"]["A"]==ctrl["revisions"]["B"]==data["revisions"]["A"]
    assert data["revisions"]==app["revisions"]
    assert ctrl["source"]==data["source"]==hashlib.sha256((HERE/"ignored.cairo").read_bytes()).hexdigest()
    assert ctrl["samples"][0]==data["samples"][0]
    assert not verify(data) and not verify(ctrl)
    vm={k.split("::")[-1]:v for k,v in data["samples"][0]["vm"].items()}
    assert set(vm)=={"zero","ordinary","high","first","second"}
    assert vm["zero"]==vm["ordinary"]==vm["high"]
    assert [vm[k]["steps"] for k in ("high","first","second")]==[17,23,27]
    assert [vm[k].get("builtin.range_check_builtin",0) for k in ("first","second")]==[0,1]
    print("Five matching cases with different first and second overflow paths")


if __name__=="__main__":
    review()
