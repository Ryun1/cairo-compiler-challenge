"""Compare incremental call costs in the pinned ERC20 application."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE,WORK,ENV,PROJECT,digest,host,parse,revision,verify
from payments import CONFIG,SRC

COUNTS = [0,1,2,8,64,256]
OPS = {"transfer":97,"read":1000000}


def source():
    result = (HERE/"scaling.cairo").read_text()
    for op,amount in OPS.items():
        for n in COUNTS:
            result += f"    #[test]\n    fn {op}_{n}() {{ {op}({n},{amount*n}); }}\n"
    return result+"}\n"


def slopes(series):
    result = {}
    for key in set.union(*(set(r) for r in series)):
        rates = [(y.get(key,0)-x.get(key,0))/(b-a)
                 for x,y,a,b in zip(series,series[1:],COUNTS,COUNTS[1:])]
        if len(set(rates))!=1:
            raise ValueError(f"Nonconstant slope for {key}: {rates}")
        if rates[0]:
            result[key] = rates[0]
    return result


def review(data):
    verify(data)
    if (data["workload"]!=hashlib.sha256(source().encode()).hexdigest() or
        data["upstream"]!=json.loads((HERE/"budget-vm.json").read_text())["upstream"]):
        raise ValueError("Unexpected token source")
    for op in OPS:
        for sample in data["samples"][:2]:
            vm = sample["vm"]
            if len(vm)!=len(COUNTS)*len(OPS):
                raise ValueError("Missing test")
            rows = [vm[f"cairo_level_tests::scaling::{op}_{n}"] for n in COUNTS]
            if op=="read":
                # The first iteration differs from later ones. Compare whole runs
                # and retain the zero-call control instead of quoting a slope.
                for n,row in zip(COUNTS,rows):
                    if row!=data["samples"][0]["vm"][f"cairo_level_tests::scaling::read_{n}"]:
                        raise ValueError("Unexpected read cost change")
                    if row["syscall.StorageRead"]-rows[0]["syscall.StorageRead"]!=2*n:
                        raise ValueError("Two limbs per balance")
                print(op,sample["arm"],"whole workload steps",[r["steps"] for r in rows])
                continue
            costs = slopes(rows)
            # Two u256 balances each occupy two storage cells.
            if (costs["syscall.CallContract"]!=1 or costs["syscall.StorageWrite"]!=4
                    or costs["syscall.StorageRead"]!=4 or costs["syscall.EmitEvent"]!=1):
                raise ValueError("Unexpected ERC20 call count")
            print(op,sample["arm"],dict(sorted(costs.items())))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new output")
    trees = {"A":WORK/"previous","B":WORK/args.candidate}
    tools = {k:t/"target/release/cairo-test" for k,t in trees.items()}
    def pins():
        return {k:dict(**revision(t),binary=digest(tools[k])) for k,t in trees.items()}
    project = WORK/"base"/PROJECT
    data = dict(machine=host(),revisions=pins(),upstream={n:digest(project/n) for n in [SRC,CONFIG]},
                workload=hashlib.sha256(source().encode()).hexdigest(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)
        (path/CONFIG).write_bytes((project/CONFIG).read_bytes())
        (path/"lib.cairo").write_bytes((project/SRC).read_bytes()+source().encode())
        for arm in "ABBA":
            text = subprocess.check_output([tools[arm],"--starknet","--print-resource-usage",path],
                cwd=trees[arm],env=ENV,text=True,timeout=240)
            vm = parse(text,len(COUNTS)*len(OPS))
            data["samples"].append(dict(arm=arm,vm=vm))
            print(arm,flush=True)
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    with args.output.open("x") as out:
        json.dump(data,out,indent=2,sort_keys=True)
        out.write("\n")
    review(data)


if __name__=="__main__":
    main()
