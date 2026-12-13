"""Time complete fresh class generation and compiled hash calculation."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time

import classes
from measure import HERE, WORK, ENV, digest, host, revision
from stack import cpu_ns

REFERENCE = HERE/"budget-classes.json"


def review(data):
    ref = json.loads(REFERENCE.read_text())
    if (data["source"]!=digest(Path(__file__)) or data["reference"]!=digest(REFERENCE) or
        data["revisions"]!=ref["revisions"] or data["machine"]!=ref["machine"]):
        raise ValueError("Different class driver or build")
    rows = data["samples"]
    if "".join(r["arm"] for r in rows)!="ABBA"*12:
        raise ValueError("Incomplete trial")
    for case in classes.CASES:
        for metric in ("wall","cpu"):
            values = [r[case][metric]/1e6 for r in rows]
            if min(values)<=0:
                raise ValueError("Missing timing")
            changes = [(b+c)/(a+d)-1 for a,b,c,d in zip(*(values[j::4] for j in range(4)))]
            print(case,metric,*(round(median(values[j::4]),1) for j in range(4)),
                  round(100*median(changes),2),"%",sum(x<0 for x in changes),"/",len(changes))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--repo",type=Path,default=WORK.parents[1]/"starknet-zig")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    ref = json.loads(REFERENCE.read_text())
    classes.review(ref)
    trees = {"A":WORK/"previous","B":WORK/"refine"}
    tools = {a:WORK/(t.name+"-classes") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(tools[a])) for a,t in trees.items()}
    data = dict(revisions=pins(),source=digest(Path(__file__)),reference=digest(REFERENCE),
                machine=host(),samples=[])
    if data["revisions"]!=ref["revisions"]:
        raise ValueError("Compiler or driver changed")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        if classes.prepare(args.repo,Path(tmp))!=ref["inputs"]:
            raise ValueError("Input changed")
        for i,arm in enumerate("ABBA"*12):
            sample = dict(arm=arm)
            for case in classes.CASES:
                cpu = cpu_ns()
                start = time.perf_counter_ns()
                out = subprocess.check_output([tools[arm],case,Path(tmp)/case],text=True,
                                               cwd=trees[arm],env=ENV,timeout=180)
                sample[case] = dict(wall=time.perf_counter_ns()-start,cpu=cpu_ns()-cpu)
                row = json.loads(out)
                row["selectors"] = {k:[e["selector"] for e in v] for k,v in row.pop("entries").items()}
                row["abi"] = hashlib.sha256(json.dumps(row["abi"],sort_keys=True).encode()).hexdigest()
                if row!=ref["samples"][i%4]["classes"][case]:
                    raise ValueError("Changed artifact in "+case)
            data["samples"].append(sample)
            print(i,arm,round(sum(sample[c]["wall"] for c in classes.CASES)/1e9,2),flush=True)
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
