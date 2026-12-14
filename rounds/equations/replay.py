"""Rebuild inputs and counters. Keep one compressed audit record for each complete run."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import tempfile

from stress import HERE,run,graphs,FIRST,SEEDS

CHECK=run.WORK/"eqrun/check"


def check(root,partial):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    meta=json.loads((root/"manifest.json").read_text())
    control=HERE/"control"
    aa=json.loads((control/"manifest.json").read_text())
    old=json.loads((HERE.parent/"relation/one.json").read_text())
    new=json.loads((HERE.parent/"residual/one.json").read_text())
    previous=old
    for name in ("linearmul","endpoint","residual"):
        current=json.loads((HERE.parent/name/"one.json").read_text())
        assert previous["revisions"]["B"]==current["revisions"]["A"]
        assert previous["machine"]==current["machine"]
        previous=current
    assert old["machine"]==new["machine"]
    ref=dict(machine=old["machine"], revisions=dict(A=old["revisions"]["A"], B=new["revisions"]["B"]))
    assert aa["generator"]==meta["generator"]==run.digest(HERE/"graphs.py")
    assert aa["seeds"]==[FIRST] and meta["seeds"]==list(SEEDS)
    assert meta["machine"]==aa["machine"]==ref["machine"]
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==meta["revisions"]["A"]
    assert meta["revisions"]==ref["revisions"]
    trial=run.review(control/f"{FIRST}.json",FIRST)
    assert not trial["changes"]
    assert trial["baseline"]==run.review(root/f"{FIRST}.json",FIRST)["baseline"]
    counters,metrics=Counter(),Counter()
    cost=Counter()
    worst={}
    for seed in SEEDS:
        src=root/f"{seed}.json"
        if partial and not src.exists():
            break
        row=run.review(src,seed)
        cases=graphs.source(seed).split("\n\n")
        assert len(cases)==64
        def label(n):
            i=int(n.split("_")[-1])
            return graphs.KINDS[i%8],"panic" if "#[should_panic" in cases[i] else "ok"
        for n,data in row["baseline"].items():
            g,r=label(n)
            counters[g,r]+=1
            for f,v in data.items():
                cost[g,r,f,"A"]+=v
                cost[g,r,f,"B"]+=v
        for n,f,x,y in row["changes"]:
            g,r=label(n)
            cost[g,r,f,"B"]+=y-x
            metrics[g,r,f,y>x]+=1
            if y>x:
                worst[r,f]=max(worst.get((r,f),(0,)),(y-x,seed,n,x,y))
    if not partial:
        assert sum(counters.values())==64*len(SEEDS)
    print("tested",sum(counters.values()),"panics",sum(v for (_,r),v in counters.items() if r=="panic"))
    for f in ("steps","gas","holes","builtin.range_check_builtin"):
        print(f,{(r,d):sum(metrics[g,r,f,d] for g in graphs.KINDS)
                 for r in ("ok","panic") for d in (False,True)})
    for g,r in sorted(counters):
        print(g,r,counters[g,r],*[cost[g,r,f,arm] for f in ("steps","gas") for arm in "AB"])
    print("worst",worst)


def archive():
    check(CHECK,False)
    with (HERE/"receipts.jsonl.gz").open("xb") as f:
        with gzip.GzipFile(fileobj=f,mode="wb",mtime=0) as fp:
            for name in ["manifest",*SEEDS]:
                record=json.loads((CHECK/f"{name}.json").read_text())
                fp.write(json.dumps(record,sort_keys=True,separators=(",",":")).encode()+b"\n")


def verify():
    with tempfile.TemporaryDirectory() as tmp:
        with gzip.open(HERE/"receipts.jsonl.gz","rb") as fp:
            for name in ["manifest",*SEEDS]:
                (Path(tmp)/f"{name}.json").write_bytes(fp.readline())
            assert not fp.readline()
        check(Path(tmp),False)


if __name__=="__main__":
    if "--partial" in sys.argv:
        check(CHECK,True)
    elif "--archive" in sys.argv:
        archive()
    else:
        verify()
