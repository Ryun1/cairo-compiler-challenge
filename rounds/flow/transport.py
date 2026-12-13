"""Test growing live expression tables on branches with byte-identical Sierra."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
from statistics import median

from measure import HERE, ENV, WORK, digest, host, revision
from stack import cpu_ns

SIZES = [8,32,128,256]


def source(n):
    lines = ["pub fn fee_table(x: felt252, rate: felt252, index: u32) -> felt252 {",
             "    let base = x * rate;"]
    lines.extend(f"    let a{i} = (x + {i+1}) * rate;" for i in range(n))
    lines.append("    let quote = match index {")
    lines.extend(f"        {i} => a{i} + base," for i in range(n))
    lines += ["        _ => base,", "    };", "    quote + rate * x", "}"]
    return "\n".join(lines) + "\n"


def proof():
    out = subprocess.check_output(["lean","-DwarningAsError=true", HERE/"Transport.lean"],text=True)
    if "sorryAx" in out:
        raise ValueError("Incomplete proof")
    return out


def inputs():
    return {str(n): hashlib.sha256(source(n).encode()).hexdigest() for n in SIZES}


def review(data):
    if data["proof"] != proof() or data["inputs"] != inputs() or data["driver"] != digest(Path(__file__)):
        raise ValueError("Changed proof or driver")
    for n in SIZES:
        rows = [r for r in data["samples"] if r["size"] == n]
        if data["cycles"] < 2 or "".join(r["arm"] for r in rows) != "ABBA"*data["cycles"]:
            raise ValueError("Missing ABBA")
        if len({r["sha256"] for r in rows}) != 1 or min(r["bytes"] for r in rows) <= 100:
            raise ValueError("Different Sierra")
        for key in ["wall_ns", "cpu_ns"]:
            ns = [r[key] for r in rows]
            if min(ns) <= 0:
                raise ValueError("Bad time")
            ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(ns[j::4] for j in range(4)))]
            print(n,key,*(round(median(ns[j::4])/1e6,2) for j in range(4)),
                  round(median(ratios),3),sum(x>1 for x in ratios),"/",len(ratios))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--cycles",type=int,default=8)
    p.add_argument("--baseline",default="meet")
    p.add_argument("--candidate",default="cse")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh file")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-compile" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),proof=proof(),inputs=inputs(),
                driver=digest(Path(__file__)),cycles=args.cycles,samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        f = Path(tmp)/"fees.cairo"
        result = Path(tmp)/"fees.sierra"
        for i in range(args.cycles):
            for n in SIZES[::1 if i%2==0 else -1]:
                f.write_text(source(n))
                for arm in "ABBA":
                    with result.open("wb") as out:
                        start = time.perf_counter_ns(),cpu_ns()
                        subprocess.run([tools[arm],"-s","-r",f],env=ENV,cwd=trees[arm],
                                       check=True,timeout=180,stdout=out)
                        wall,cpu = time.perf_counter_ns()-start[0],cpu_ns()-start[1]
                    data["samples"].append(dict(arm=arm,size=n,wall_ns=wall,cpu_ns=cpu,
                        sha256=digest(result), bytes=result.stat().st_size))
            print("cycle",i+1,flush=True)
            if pins() != data["revisions"]:
                raise ValueError("Changed compiler")
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    review(data)


if __name__ == "__main__":
    main()
