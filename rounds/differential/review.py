"""Replay all source, panic and counter fingerprints including every increase."""
from collections import Counter
from pathlib import Path
import json

from run import graphs,HERE, digest, review


def load(base,seed0,count):
    meta=json.loads((base/"manifest.json").read_text())
    assert meta["generator"]==digest(HERE/"graphs.py")
    assert meta["seeds"]==list(range(seed0,seed0+count))
    assert {p.stem for p in base.glob("*.json")}=={"manifest",*map(str,meta["seeds"])}
    return meta,[review(base/(str(s)+".json"),s) for s in meta["seeds"]]


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    ctl,[same]=load(HERE/"control",43980,1)
    meta,rows=load(HERE/"check",43980,128)
    assert ctl["revisions"]["A"]==ctl["revisions"]["B"]==meta["revisions"]["A"]
    assert ctl["machine"]==meta["machine"] and not same["changes"]
    assert same["baseline"]==rows[0]["baseline"]
    assert meta["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert meta["revisions"]["B"]["commit"]=="3f17988a10cc3da19947fae9a7d23fed0c9811a4"
    print("cases",64*len(rows),"panics",sum(r["panic"] for r in rows))
    counts=Counter()
    worst={}
    for r in rows:
        cases=graphs.source(r["seed"]).split("\n\n")
        assert len(cases)==64
        for n,k,x,y in r["changes"]:
            if k=="steps" and y>x:
                assert "#[should_panic" in cases[int(n.split("_")[-1])]
            counts[k,"increase" if y>x else "reduction"]+=1
            if y>x:
                worst[k]=max(worst.get(k,(0,)),(y-x,r["seed"],n,x,y))
    for k,v in sorted(counts.items()):
        print(*k,v)
    print("largest increases",worst)


if __name__=="__main__":
    main()
