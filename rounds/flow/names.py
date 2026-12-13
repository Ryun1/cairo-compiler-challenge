"""Compare readable ID emission and warm full builds across compiler revisions."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import tempfile

from measure import ENV, HERE, WORK, PROJECT, digest, host, revision
from recompile import MODES

TREES = {"A":WORK/"meet", "B":WORK/"names"}
DRIVERS = ["names","recompile"]


def pins():
    return {a:dict(**revision(t), tools={k:digest(WORK/(t.name+"-"+k)) for k in DRIVERS})
            for a,t in TREES.items()}


def sources():
    return {f:digest(HERE/f) for f in ["names.py","names.rs","recompile.rs","Names.lean"]}


def proof():
    out = subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Names.lean"], text=True)
    if "sorryAx" in out:
        raise ValueError("Unexpected axioms")
    return out


def review(data):
    if data["sources"]!=sources() or data["proof"]!=proof():
        raise ValueError("Modified inputs")
    cold = json.loads((HERE/"combined.json").read_text())
    expected = cold["samples"][0]["programs"]["starknet"]["sha256"]
    fresh = json.loads((HERE/"recompile.json").read_text())["samples"]
    for mode in ["names",*MODES]:
        rows = [s for s in data["samples"] if s["mode"]==mode]
        if "".join(s["arm"] for s in rows)!="ABBA"*data["cycles"] or data["cycles"]<2:
            raise ValueError("Missing comparison")
        outputs = ([expected] if mode=="names" else
                   next(s["outputs"] for s in fresh if s["arm"]=="fresh" and s["mode"]==mode))
        if any(s["outputs"]!=outputs or len(s["ns"])!=12 or min(s["ns"])<=0 for s in rows):
            raise ValueError(f"Missing sample or changed program for {mode}")
        times = [median(r["ns"])/1e6 for r in rows]
        ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(times[j::4] for j in range(4)))]
        print(mode,*(round(median(times[j::4]),3) for j in range(4)),
              round(median(ratios),3),sum(x>1 for x in ratios),"/",len(ratios))


def run(tree,mode,path):
    if mode=="names":
        with (path/"program").open("wb") as out:
            result = subprocess.run([WORK/(tree.name+"-names"),PROJECT,"--starknet"],
                cwd=tree,env=ENV,check=True,stdout=out,stderr=subprocess.PIPE)
        times = json.loads(re.search(rb"^timings (.*)$",result.stderr,re.M).group(1))
        return times,[digest(path/"program")]
    text = subprocess.check_output([WORK/(tree.name+"-recompile"),"B",mode,path],
                                   cwd=tree,env=ENV,text=True)
    ns = [int(x.split()[1]) for x in text.splitlines()[1:]]
    return ns,[digest(path/f"{i}.sierra") for i in range(13)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--cycles",type=int,default=4)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    data = dict(machine=host(),cycles=args.cycles,sources=sources(),proof=proof(),
                revisions=pins(),samples=[])
    for cycle in range(args.cycles):
        for mode in ["names",*MODES]:
            for arm in "ABBA":
                with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                    times, hashes = run(TREES[arm],mode,Path(tmp))
                print(cycle,mode,arm,median(times)/1e6,hashes[0][:10],flush=True)
                data["samples"].append(dict(mode=mode,arm=arm,ns=times,outputs=hashes))
        if data["revisions"] != pins():
            raise ValueError("Changed compiler")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__ == "__main__":
    main()
