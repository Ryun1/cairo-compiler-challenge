"""Replay a module-level language scorecard including all adverse movements."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import staking
import examples
import core
from measure import verify

HERE = Path(__file__).resolve().parent
METRICS = ("steps","gas","holes","builtin.range_check_builtin","builtin.bitwise_builtin")


def read(name, root=HERE):
    return json.loads((root / (name+".json")).read_text())


def report(a,b,name):
    counts = []
    for k in METRICS:
        delta = [b[n].get(k,0) - v.get(k,0) for n,v in a.items()]
        counts.append((sum(d<0 for d in delta), sum(d>0 for d in delta), sum(delta)))
    print(f"{name:<29s} {len(a):4d}", *("%3d/%2d/%9d"%c for c in counts))
    return counts


def score(root):
    paired = read("one",root)
    assert paired == read("two",root)
    revisions = paired["revisions"]
    a,b = [s["vm"] for s in paired["samples"][:2]]
    assert paired["application"]
    assert paired["source"] == read("control")["source"]
    assert set(a)==set(read("control")["samples"][0]["vm"])
    verify(paired)
    print("Suite, N, reductions / increases / net delta for", *METRICS)
    for prefix in ("cases::","cairo_level_tests::"):
        old = {n:v for n,v in a.items() if n.startswith(prefix)}
        report(old,b,prefix)
    data = read("core",root)
    assert revisions == data["revisions"] and data["machine"] == paired["machine"]
    library = data["baseline"]
    candidate = {n:dict(row) for n,row in library.items()}
    for n,k,x,y in core.review(data):
        candidate[n][k] = y
    report(library,candidate,"corelib")
    if root==HERE:
        control=read("control")
        assert not verify(control)
        assert control["revisions"]["A"] == control["revisions"]["B"] == revisions["A"]
        assert a == control["samples"][0]["vm"]
        assert revisions["A"]["commit"] == "f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
        assert revisions["B"]["commit"] == "d83ac0f5cefea612bf988caff826020e99ce5b14"
        examples.bench.review(control)
        trials=[read("staking-"+k) for k in ("control","one","two")]
        for arm in ("A","B"):
            assert trials[1]["revisions"][arm]["tree"] == revisions[arm]["tree"]
        staking.review(trials)
    groups=defaultdict(dict)
    for n,row in library.items():
        groups[n.split("::")[2]][n]=row
    for k in sorted(groups):
        report(groups[k],candidate,k)
    for n,row in sorted(a.items()):
        if n.endswith("_96") or (n.startswith("cairo_level_tests::") and row!=b[n]):
            print(n,*(f"{f} {row.get(f,0)} -> {b[n].get(f,0)}" for f in METRICS if row.get(f,0)!=b[n].get(f,0)))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    score(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE)
