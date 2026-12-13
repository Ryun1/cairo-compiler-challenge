"""Repeat the fixed downstream probe on the prior and selected compiler."""
import argparse
import json
from pathlib import Path
from statistics import median
import tempfile

from measure import HERE, WORK, digest, host, revision
from judge import identity, scarb_probes

FILES = {"A":HERE.parent/"incremental/one.json","B":HERE/"budget-one.json"}


def pins():
    return {arm:json.loads(path.read_text())["revisions"]["B"] for arm,path in FILES.items()}


def review(data):
    if data["judge"]!=identity() or data["revisions"]!=pins() or data["driver"]!=digest(Path(__file__)):
        raise ValueError("Wrong inputs")
    rows = data["samples"]
    if "".join(r["arm"] for r in rows)!="ABBA"*16:
        raise ValueError("Incomplete comparison")
    for arm,path in FILES.items():
        record = json.loads(path.read_text())
        expected = record["samples"][1]
        if record["machine"]!=data["machine"] or expected["arm"]!="B":
            raise ValueError("Changed host or control")
        for row in rows:
            if row["arm"]!=arm:
                continue
            if row["artifacts"]!={k:v for k,v in expected["artifacts"].items() if k.startswith("scarb.")}:
                raise ValueError("Changed output")
            if set(row["raw"])!=set(expected["raw_downstream"]) or set(row["metrics"])!={
                k for k in expected["metrics"] if k.startswith("scarb.")
            }:
                raise ValueError("Incomplete probe")
    for k in sorted(rows[0]["metrics"]):
        samples = [r["metrics"][k] for r in rows]
        if min(samples)<=0:
            raise ValueError("Missing measurement")
        changes = [(b+c)/(a+d)-1 for a,b,c,d in zip(*(samples[j::4] for j in range(4)))]
        print(k,*(round(median(samples[j::4]),2) for j in range(4)),
              round(100*median(changes),2),"%",sum(x<0 for x in changes),"/",len(changes))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh output path")
    trees = {"A":WORK/"previous","B":WORK/"refine"}
    data = dict(revisions=pins(),machine=host(),judge=identity(),driver=digest(Path(__file__)),samples=[])
    tools = {a:WORK/("scarb-"+r["tree"])/"target/release/scarb" for a,r in data["revisions"].items()}
    def check():
        for a,t in trees.items():
            rev = data["revisions"][a]
            if digest(tools[a])!=rev["executables"]["scarb"] or any(
                rev[k]!=v for k,v in revision(t).items()
            ):
                raise ValueError("Wrong compiler")
    check()
    for i,arm in enumerate("ABBA"*16):
        row = dict(arm=arm,metrics={},artifacts={},raw={})
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            scarb_probes(tools[arm],Path(tmp),row["metrics"],row["artifacts"],row["raw"],
                         trees[arm]/"corelib/src")
        data["samples"].append(row)
        print(i,arm,row["metrics"]["scarb.4t.edit.wall_ms"],flush=True)
    check()
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
