"""Cold compiler comparisons across multiple ABBA cycles."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time

from measure import HERE, ENV, PROJECT, WORK, digest, host, revision
from stack import cpu_ns, drivers, kernel

CASES = ["hash", "consumer", "straight", "starknet"]


def review(data):
    if data["sources"] != inputs():
        raise ValueError("Changed experiment")
    rows = data["samples"]
    cycles = data["cycles"]
    if cycles < 2 or "".join(r["arm"] for r in rows) != "ABBA"*cycles:
        raise ValueError("Wrong number or order of samples")
    for name in CASES:
        samples = [s["programs"][name] for s in rows]
        if len({(s["bytes"],s["sha256"]) for s in samples}) != 1 or samples[0]["bytes"] < 100:
            raise ValueError(f"Output differs for {name}")
        for metric in ["cpu_ns", "wall_ns"]:
            ns = [s[metric] for s in samples]
            if min(ns) <= 0:
                raise ValueError("Invalid timings")
            ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(ns[j::4] for j in range(4)))]
            print(name, metric, *(round(median(ns[j::4])/1e6,1) for j in range(4)),
                  round(median(ratios),3), sum(r>1 for r in ratios), "/",cycles)


def inputs():
    return {f:digest(HERE/f) for f in ["program.rs","compile.py","stack.py","link.py"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--cycles", type=int, default=12)
    parser.add_argument("--baseline", default="stack")
    parser.add_argument("--candidate", default="demand")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new output")
    trees = {"A": WORK/args.baseline, "B":WORK/args.candidate}
    def pins():
        return {a:dict(**revision(t), tools={k:digest(p) for k,p in drivers(t).items() if k != "micro"})
                for a,t in trees.items()}
    initial = pins()
    data = dict(revisions=initial, machine=host(), sources=inputs(), cycles=args.cycles, samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        temp = Path(directory)
        files = {"hash":HERE.parents[1]/"workloads/hash.cairo",
                 "consumer":HERE.parents[1]/"workloads/consumer/src/lib.cairo",
                 "straight":temp/"sequence.cairo"}
        files["straight"].write_text(kernel(2048))
        data["inputs"] = {name:digest(path) for name,path in files.items()}
        hashes = {}
        for i, arm in enumerate("ABBA"*args.cycles):
            tree = trees[arm]
            tools = drivers(tree)
            programs = {}
            commands = {k:[tools["compiler"],"-s","-r",v] for k,v in files.items()}
            commands["starknet"] = [tools["project"],PROJECT,"--starknet"]
            # Rotate project order between cycles, keeping it fixed within a cycle.
            offset = i//4 % len(CASES)
            for name in CASES[offset:] + CASES[:offset]:
                path = temp/"program.sierra"
                with path.open("wb") as f:
                    start = time.perf_counter_ns(), cpu_ns()
                    subprocess.run(commands[name], stdout=f, cwd=tree, env=ENV, check=True, timeout=300)
                    wall, cpu = time.perf_counter_ns()-start[0], cpu_ns()-start[1]
                programs[name] = dict(sha256=digest(path),bytes=path.stat().st_size,cpu_ns=cpu,wall_ns=wall)
                h = programs[name]["sha256"]
                if hashes.setdefault(name,h) != h:
                    raise ValueError(f"Different output for {name}")
            data["samples"].append(dict(arm=arm, programs=programs))
            print(i, arm, *(round(programs[k]["cpu_ns"]/1e6,2) for k in CASES), flush=True)
            if i%4 == 3 and (pins() != initial or data["sources"] != inputs()):
                raise ValueError("Changed build")
    with args.output.open("x") as out:
        json.dump(data,out,indent=2,sort_keys=True)
        out.write("\n")
    review(data)


if __name__ == "__main__":
    main()
