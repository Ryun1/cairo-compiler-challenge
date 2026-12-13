"""Measure compiled test program sizes. Instruction words exclude constant data."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE, WORK, ENV, PROJECT, digest, host, revision
from payments import CONFIG, SRC


def sources():
    return {k:digest(HERE/k) for k in ["payments.cairo","footprint.py","footprint.rs"]}


def review(data):
    if data["sources"]!=sources() or "".join(r["arm"] for r in data["samples"])!="ABBA":
        raise ValueError("Wrong driver or order")
    a,b,c,d = data["samples"]
    if a!=d or b!=c:
        raise ValueError("Unstable sizes")
    for name in ["payments","starknet"]:
        for k in ["functions","statements","instructions","words"]:
            old,new = a[name][k],b[name][k]
            if min(old,new)<=0:
                raise ValueError("Invalid size")
            print(name,k,old,new,round((new/old-1)*100,2))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="shared")
    p.add_argument("--candidate",required=True)
    args=p.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh file")
    trees={"A":WORK/args.baseline,"B":WORK/args.candidate}
    drivers={a:WORK/(t.name+"-footprint") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(drivers[a])) for a,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),sources=sources(),samples=[])
    upstream=WORK/"base"/PROJECT
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        (root/CONFIG).write_bytes((upstream/CONFIG).read_bytes())
        (root/"lib.cairo").write_bytes((upstream/SRC).read_bytes()+(HERE/"payments.cairo").read_bytes())
        for arm in "ABBA":
            row=dict(arm=arm)
            for name,path in [("payments",root),("starknet",PROJECT)]:
                out=subprocess.check_output([drivers[arm],path,"--starknet"],cwd=trees[arm],
                                            env=ENV,text=True,timeout=300)
                funcs,stmts,inst,words=map(int,out.split())
                row[name]=dict(functions=funcs,statements=stmts,instructions=inst,words=words)
            data["samples"].append(row)
    if data["revisions"]!=pins():
        raise ValueError("Changed compiler")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
