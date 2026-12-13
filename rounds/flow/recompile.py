"""Time disk snapshot to compiled test program. Compare every output with fresh."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from statistics import median

from measure import ENV, HERE, WORK, digest, host, revision

MODES = ["contract","dependency"]
ARMS = ["fresh","A","B","B","A"]


def review(data):
    if data["source"] != digest(HERE/"recompile.rs") or data["driver"] != digest(Path(__file__)):
        raise ValueError("Changed driver")
    if len(data["samples"]) != len(MODES)*len(ARMS):
        raise ValueError("Wrong sample count")
    for mode in MODES:
        rows = [s for s in data["samples"] if s["mode"] == mode]
        if [r["arm"] for r in rows] != ARMS:
            raise ValueError("Missing ABBA or reference")
        for row in rows:
            times = row["ns"]
            if len(times)!=13 or any(not 0<x<y for x,y in times):
                raise ValueError("Invalid timings")
            if len(set(row["outputs"]))!=13 or row["outputs"] != rows[0]["outputs"]:
                raise ValueError(f"Stale or different Sierra for {mode} {row['arm']}")
        fresh,a,b,c,d = [median(y for x,y in r["ns"][1:])/1e6 for r in rows]
        print(mode,"fresh / ABBA", *(round(x,2) for x in [fresh,a,b,c,d]),
              "ratio",round((a+d)/(b+c),3))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--tree",default="meet")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    tree = WORK/args.tree
    driver = WORK/(args.tree+"-recompile")
    def pins():
        return dict(source=digest(HERE/"recompile.rs"),driver=digest(Path(__file__)),
                    binary=digest(driver),revision=revision(tree))
    initial = pins()
    samples = []
    for mode in MODES:
        for arm in ARMS:
            with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                out = subprocess.check_output([driver,arm,mode,tmp],cwd=tree,text=True,env=ENV)
                times = [list(map(int,line.split())) for line in out.splitlines()]
                hashes = [digest(Path(tmp)/f"{i}.sierra") for i in range(13)]
            samples.append(dict(mode=mode,arm=arm,ns=times,outputs=hashes))
            print(mode,arm,median(y for x,y in times[1:])/1e6,len(set(hashes)),flush=True)
    if pins()!=initial:
        raise ValueError("Changed build")
    data = dict(**initial,machine=host(),samples=samples)
    with args.output.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data)


if __name__ == "__main__":
    main()
