"""Validate exact controls, release binaries, unchanged suites and edge tradeoffs."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import edges
import classes
import core
from measure import verify

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / (name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    samples, control, specific = (load(n) for n in ("one","aa","edges"))
    assert specific == load("repeat") and samples == load("two")
    assert control["revisions"]["A"] == control["revisions"]["B"] == specific["revisions"]["A"]
    assert not verify(control) and control["samples"][0] == specific["samples"][0]
    assert samples["revisions"] == specific["revisions"] == load("core")["revisions"]
    assert samples["revisions"]["A"]["commit"] == "d83ac0f5cefea612bf988caff826020e99ce5b14"
    assert samples["revisions"]["B"]["commit"] == "674e76b401ae3aafb5fa064624e951f6ff86075e"
    assert samples["samples"][0]["vm"] == load("../language/one")["samples"][1]["vm"]
    for data in (control,specific):
        edges.bench.review(data)
    changes = verify(specific)
    assert Counter(b-a for _,k,a,b in changes if k=="steps") == {1:16,-7:6,-8:6,-6:1}
    assert all(y<x for _,k,x,y in changes if k!="steps")
    assert {n.rsplit("::",1)[-1] for n,k,x,y in changes if y>x} == {
        f"{operation}_{i}" for operation in ("read","wide","inspect","live_len") for i in (0,2,5,6)}
    assert not core.review(load("core"))
    changes = verify(samples)
    assert len(changes)==12
    for n,k,x,y in changes:
        assert n.startswith("cases::cases::indexed_") and x>y
        length=int(n.rsplit("_",1)[-1])
        if length:
            assert x-y == length * {"steps":6,"builtin.range_check_builtin":1,"gas":670}[k]
    artifacts = load("classes")
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"]==artifacts["samples"][1]["classes"]
    for arm in ("A","B"):
        assert artifacts["revisions"][arm]["tree"] == samples["revisions"][arm]["tree"]
    subprocess.run(["lean","-DwarningAsError=true",HERE/"Index.lean"],check=True)
    subprocess.run([sys.executable,HERE.parent/"language/review.py",HERE],check=True)


if __name__=="__main__":
    main()
