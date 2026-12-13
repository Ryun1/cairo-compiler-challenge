"""Review all snapshot trials, with separate controls and within-cycle comparisons."""
from pathlib import Path
import json
import statistics
import subprocess
import sys
import cycle

HERE=cycle.HERE
med=statistics.median
SERIES=("07fe781fb2be8a7b4ab25533af8860ee6c7b6ed6",
        "43a8a5bdf9b04c07377cc3c8bc3588e152df4297",
        "11fe17d879b4ec1e852ed48a7481bb07a562edaa")


def read(root,mode,seed):
    d=json.loads((root/"receipts"/f"{mode}{seed}.json").read_text())
    cycle.validate(d)
    assert d["control"]==(seed==0) and d["mode"]==mode and d["seed"]==seed
    assert d["order"]=="ABBA"
    assert d["steps"]==dict(bulk=240,cycle=12)[mode]*(2 if seed else 1)
    return d


def review(bindings=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    out=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Slots.lean"],text=True)
    assert "sorryAx" not in out and "Slots.release" in out
    root=HERE.parent/"bindings" if bindings else HERE
    base=read(root,"bulk",1)
    assert [base["pins"][k]["commit"] for k in "AB"]==list(SERIES[int(bindings):][:2])
    for mode,seeds in (("bulk",range(1,41,10)),("cycle",range(1,25,3))):
        rows=[read(root,mode,j) for j in (0,*seeds)]
        for d in rows:
            assert d["machine"]==base["machine"]
            for k in "AB":
                assert d["pins"][k]==base["pins"]["A" if d["control"] else k]
            if bindings and mode=="cycle":
                orig=read(HERE,mode,d["seed"])
                assert [r[4] for r in d["fresh"]["values"]]==[r[4] for r in orig["fresh"]["values"]]
        def report(label,fn):
            def pair(d):
                a,b,c,e=map(fn,d["samples"])
                return med((a,e)),med((b,c))
            pts=[pair(d) for d in rows[1:]]
            print(mode,label,"A/A",*[round(x,3) for x in pair(rows[0])],
                  "A/B",*[round(med(x),3) for x in zip(*pts)],
                  "B faster/smaller",sum(b<a for a,b in pts),"/",len(pts))
        report("rss MB",lambda r:r["rss"]/1e6)
        report("submit ms",lambda r:med(x[0] for x in r["values"][1:])/1e6)
        if mode=="cycle":
            for name,idx in {"all":range(12),"open only":(2,6,10),"reorder":(3,7),
                             "active":(1,4,9,11),"dependency":(5,8)}.items():
                report(name,lambda r:med(x[2] for j,x in enumerate(r["values"]) if j and j%12 in idx)/1e6)


if __name__=="__main__":
    review("--bindings" in sys.argv)
