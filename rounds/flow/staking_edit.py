"""Reload the full staking snapshot and compile after a shared constant changes."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, revision
import staking_setup


def sources():
    return {k:digest(HERE/k) for k in ["staking_edit.rs","staking_edit.py","link_staking.py"]}


def review(data):
    rows = data["samples"]
    if (data["sources"]!=sources() or data["cycles"]<2 or rows[0]["arm"]!="fresh" or
            "".join(r["arm"] for r in rows[1:])!="ABBA"*data["cycles"]):
        raise ValueError("Changed driver or missing samples")
    ref = rows[0]["outputs"]
    if len(set(ref))!=13 or len(ref)!=13:
        raise ValueError("Edits did not change the program")
    for row in rows:
        if row["outputs"]!=ref or len(row["times"])!=13 or any(
                count!=496 or not 0<x<y for count,x,y in row["times"]):
            raise ValueError("Changed output, input set or timing")
    for index in [1,2]:
        fresh,*times = [median(t[index] for t in r["times"][1:])/1e6 for r in rows]
        ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(times[j::4] for j in range(4)))]
        print("submission" if index==1 else "total","fresh",round(fresh,2),"ABBA",
              *(round(median(times[j::4]),2) for j in range(4)),
              round(median(ratios),3),sum(x>1 for x in ratios),"/",len(ratios))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--cycles",type=int,default=6)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh path")
    tree = WORK/"names"
    driver = WORK/"names-staking_edit"
    def pins():
        return dict(revision=revision(tree),binary=digest(driver),project=staking_setup.verify())
    initial = pins()
    data = dict(**initial,machine=host(),cycles=args.cycles,sources=sources(),samples=[])
    for arm in ["fresh"]+list("ABBA"*args.cycles):
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            text = subprocess.check_output([driver,staking_setup.ROOT,tmp,arm],cwd=tree,
                                           env=ENV,text=True,timeout=360)
            times = [list(map(int,line.split())) for line in text.splitlines()]
            outputs = [digest(Path(tmp)/f"{i}.sierra") for i in range(13)]
        data["samples"].append(dict(arm=arm,times=times,outputs=outputs))
        print(arm,median(x[-1] for x in times[1:])/1e6,flush=True)
    if pins()!=initial:
        raise ValueError("Input changed")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
