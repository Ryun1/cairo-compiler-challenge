"""Replay existing unchanged staking and minting wrappers on the integrated pair."""
from pathlib import Path
import importlib
import json
import sys

HERE = Path(__file__).resolve().parent
PINS = ["077c9d25b74e223da48ee043f0045641bb8dd9e6","c8dca1b63e233152403504109340fd9989e9f4c2"]


def main(name, fresh):
    if not __debug__:
        raise ValueError("Enable assertions")
    folder = HERE.parent/"regions"/{"ledger":"weighted","yearly":"limbprices","pool":"fullratio"}[name]
    sys.path.insert(0,str(folder))
    client=importlib.import_module(name)
    client.A,client.B=PINS
    client.TREES={a:client.cycle.WORK/tree for a,tree in zip("AB",("zenith","equinox"))}
    path=HERE/(name+".json")
    if fresh:
        if name in ("yearly","pool"):
            client.configure()
            data=client.entry.measure()
        else:
            data=client.measure()
        with path.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")
    data=json.loads(path.read_text())
    ref=json.loads((HERE/"app-one.json").read_text())
    assert data["machine"]==ref["machine"]
    for a,pin in zip("AB",PINS):
        assert data["revisions"][a]["commit"]==pin
        assert all(data["revisions"][a][k]==v for k,v in ref["revisions"][a].items())
    client.review(data)
    old=json.loads((folder/path.name).read_text())
    assert old["sources"]==data["sources"] and old["deps"]==data["deps"]
    for a,b in zip(old["runs"]["B"]["results"],data["runs"]["B"]["results"],strict=True):
        for k in ("input","output","status","calls","setup"):
            assert a.get(k)==b.get(k)
    print("isolated candidate rows differing",sum(
        a!=b for a,b in zip(old["runs"]["B"]["results"],data["runs"]["B"]["results"],strict=True)))


if __name__=="__main__":
    main(sys.argv[1],"--capture" in sys.argv)
