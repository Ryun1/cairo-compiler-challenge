"""Direct measurement including both snapshot validation and ID emission."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, revision
from recompile import MODES


def review(data):
    if data["sources"] != sources():
        raise ValueError("Changed experiment")
    fresh = json.loads((HERE/"recompile.json").read_text())["samples"]
    for mode in MODES:
        hashes = next(r["outputs"] for r in fresh if r["arm"]=="fresh" and r["mode"]==mode)
        rows = [r for r in data["samples"] if r["mode"]==mode]
        if "".join(r["arm"] for r in rows)!="ABBA"*data["cycles"] or data["cycles"] < 2:
            raise ValueError("Missing ABBA")
        if any(len(r["ns"])!=12 or min(r["ns"])<=0 or r["outputs"]!=hashes for r in rows):
            raise ValueError("Incomplete edits or stale program")
        times = [median(r["ns"])/1e6 for r in rows]
        ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(times[j::4] for j in range(4)))]
        print(mode,*(round(median(times[j::4]),3) for j in range(4)),
              round(median(ratios),3),sum(x>1 for x in ratios),"/",len(ratios))


def sources():
    return {k:digest(HERE/k) for k in ["recompile.rs","combined_edits.py","recompile.json"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--cycles",type=int,default=4)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose fresh path")
    trees = {"A":WORK/"meet","B":WORK/"names"}
    bins = {a:WORK/(t.name+"-recompile") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t), driver=digest(bins[a])) for a,t in trees.items()}
    data = dict(machine=host(),cycles=args.cycles,revisions=pins(),sources=sources(),samples=[])
    for i in range(args.cycles):
        for mode in MODES:
            for arm in "ABBA":
                with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                    out = subprocess.check_output([bins[arm],arm,mode,tmp],cwd=trees[arm],env=ENV,text=True)
                    times = [int(x.split()[1]) for x in out.splitlines()[1:]]
                    hashes = [digest(Path(tmp)/f"{j}.sierra") for j in range(13)]
                print(i,mode,arm,median(times)/1e6,flush=True)
                data["samples"].append(dict(mode=mode,arm=arm,ns=times,outputs=hashes))
        if data["revisions"]!=pins():
            raise ValueError("Changed driver")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
