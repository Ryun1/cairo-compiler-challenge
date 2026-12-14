"""Rerun fixed inputs with A/A and two ABBA trials at integrated compiler pins."""
from pathlib import Path
import json
import sys
import runpy

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]/"workspace"
TREES={"A":ROOT/"frontier","B":ROOT/"meridian"}
PINS={"A":"a34e53e08846f0c69c2657983905ac0af464baf0","B":"482fea4d1d22856919776b4846aa75bc0b1a82f9"}


def read(path):
    return json.loads(path.read_text())


def stage(name,out):
    source=HERE.parent/name
    sys.path.insert(0,str(source))
    m=runpy.run_path(str(source/"run.py"))
    main=m["main"]
    scope=main.__globals__
    if name=="spanproof":
        scope.update(TREES=TREES,PINS=PINS)
        if out:
            main(out)
        original="results"
    else:
        if out:
            main(*TREES.values(),out)
        original="strict-results"
    data=read(HERE/(name+".json"))
    m["review"](data)
    original=read(source/(original+".json"))
    assert original["sources"]==data["sources"]
    observed=data["samples"]["B"]["vm"]
    compare=original["samples"]["B"]["vm"]
    assert observed.keys()==compare.keys()
    delta=list(m["diff"](compare,observed))
    print("different counters from isolated build",name,len(delta))
    for row in delta:
        print(row)
    app=read(HERE/"app-one.json")
    assert data["revisions"]==app["revisions"] and data["machine"]==app["machine"]
    for k,tree in TREES.items():
        assert data["revisions"][k]["commit"]==PINS[k]
        linked=read(HERE.parent/tree.name/"link.json")
        assert all(linked["compiler"]["libs"][lib]==v for lib,v in data["libraries"][k].items())


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    for name in ("spanproof","dynamic"):
        if len(sys.argv)==1 or name==sys.argv[1]:
            stage(name,HERE/(name+".json") if len(sys.argv)>1 else None)
