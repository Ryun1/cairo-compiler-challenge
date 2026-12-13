"""Replay the tree proof, explicit set correspondence receipts and CPU boundary controls."""
import json
from pathlib import Path
import subprocess
import sys

import inspect_driver as stage
import compile as cli
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core

PINS=["3bbc7bd241b0b0c60021b5b4139ba4558a79503f","ac11533ffa2bb8a2b53db3f7b38b631dd7c11f2b"]


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Tree.lean"],text=True)
    assert "sorryAx" not in proof
    for name in ("align","skip","parent","meet","query","reserve"):
        assert f"Dominance.{name}" in proof
    print(proof.splitlines()[-1])
    meta=json.loads((HERE/"release/manifest.json").read_text())
    assert meta["cycles"]==5 and meta["limit"]==256
    assert [meta["revisions"][k]["commit"] for k in "AB"]==PINS
    cli.review(HERE/"release")
    data=stage.review(HERE/"stages.json")
    assert data["revisions"]==meta["revisions"] and data["machine"]==meta["machine"]
    lib=json.loads((HERE/"core.json").read_text())
    assert not core.review(lib) and lib["machine"]==meta["machine"]
    p=lib["revisions"]
    for k in "AB":
        assert all(p[k][key]==meta["revisions"][k][key] for key in ("commit","tree","cargo_lock"))
    for prefix,code,count in [("app","language/examples.py",146),("linear","relation/fixtures.py",564)]:
        _,delta=suite(HERE,prefix,code,count,p,lib["machine"])
        assert not delta


if __name__=="__main__":
    check()
