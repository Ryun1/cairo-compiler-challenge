"""Check observed storage effects at entry, paired iterations, odd tails and early exit."""
import argparse
import json
from pathlib import Path
import subprocess

from measure import ENV, HERE, WORK, digest, host, parse, revision, verify

COUNTS = dict(empty=0, single=1, pair=2, odd=3, limit=255, before_first=0,
              before_second=1, before_third=2, before_last=254)


def review(data):
    if data["source"]!=digest(HERE/"short.cairo"):
        raise ValueError("Changed test")
    changes = verify(data)
    for row in data["samples"]:
        if len(row["vm"])!=len(COUNTS):
            raise ValueError("Incomplete suite")
        for name,writes in COUNTS.items():
            record = row["vm"]["short::short::"+name]
            if record.get("syscall.StorageWrite",0)!=writes or record["syscall.StorageRead"]!=writes+1:
                raise ValueError("Wrong storage effects")
    for change in changes:
        print(*change)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="previous")
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/args.baseline, "B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    src = HERE/"short.cairo"
    data = dict(machine=host(),revisions=pins(),source=digest(src),samples=[])
    for arm in "ABBA":
        out = subprocess.check_output([tools[arm],"--starknet","--print-resource-usage","-s",src],
                                      cwd=trees[arm],env=ENV,text=True,timeout=120)
        data["samples"].append(dict(arm=arm,vm=parse(out,len(COUNTS))))
    if pins()!=data["revisions"]:
        raise ValueError("Changed build")
    review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
