"""Project equality state while preserving downstream observations."""
from pathlib import Path
import json
import subprocess
import sys
import measure_projection as stage

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    out=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Project.lean"],text=True)
    assert "sorryAx" not in out
    assert all("Projection."+k in out for k in ("sameTrace","exits"))
    meta=stage.verify(HERE/"release",stage.PINS.values())
    lib=json.loads((HERE/"core.json").read_text())
    assert lib["machine"]==meta["machine"] and not core.review(lib)
    pins=lib["revisions"]
    prev=HERE.parent/"dominance"
    for arm in "AB":
        assert all(meta["revisions"][arm][k]==v for k,v in pins[arm].items())
    assert pins["A"]==json.loads((prev/"core.json").read_text())["revisions"]["B"]
    for name,src,n in [("app","language/examples.py",146),("linear","relation/fixtures.py",564)]:
        data,delta=suite(HERE,name,src,n,pins,lib["machine"])
        assert not delta
        assert data["samples"][0]["vm"]==json.loads((prev/(name+"-one.json")).read_text())["samples"][1]["vm"]


if __name__=="__main__":
    check()
