"""Isolate stack updates from compiler latency and require identical generated code."""
import argparse
import json
from pathlib import Path
import resource
from statistics import median
import subprocess
import tempfile
import time

from measure import HERE, WORK, ENV, PROJECT, digest, host, revision

TREES = {"A": WORK/"guards", "B": WORK/"stack"}
SIZES = [64,256,1024,4096,16384,32768]
KERNELS = [128,512,2048]
SOURCES = ["Stack.lean","stack.rs","program.rs","stack.py","link.py"]


def kernel(n):
    return ("pub fn accumulate(mut x: felt252, y: felt252, z: felt252) -> felt252 {\n"
            + "    x = x * y + z;\n" * n + "    x\n}\n")


def drivers(tree):
    return {"micro":WORK/(tree.name+"-micro"), "project":WORK/(tree.name+"-program"),
            "compiler":tree/"target/release/cairo-compile"}


def pins():
    return {a:dict(**revision(t), tools={k:digest(p) for k,p in drivers(t).items()}) for a,t in TREES.items()}


def review(data):
    if data["sources"] != {f:digest(HERE/f) for f in SOURCES}:
        raise ValueError("Source changed")
    proof = subprocess.check_output(["lean","-DwarningAsError=true", HERE/"Stack.lean"], text=True)
    if proof != data["proof"] or "sorryAx" in proof:
        raise ValueError("Proof mismatch")
    rows = data["samples"]
    if "".join(r["arm"] for r in rows) != "ABBA":
        raise ValueError("Wrong order")
    def report(label, times):
        print(label, *(round(v/1e6, 4) for v in times), round((times[0]+times[3])/(times[1]+times[2]),2))
    for n in SIZES:
        seq = [row["micro"][str(n)] for row in rows]
        if any(len(r) != 7 or min(r) <= 0 for r in seq):
            raise ValueError("Bad micro samples")
        report(n,[median(r) for r in seq])
    for name in ["hash","starknet",*map(str,KERNELS)]:
        entries = [s["programs"][name] for s in rows]
        if len({e["sha256"] for e in entries}) != 1 or any(e["bytes"] < 10 for e in entries):
            raise ValueError(f"Different code for {name}")
        for metric in ["cpu_ns", "wall_ns"]:
            times = [e[metric] for e in entries]
            if min(times) <= 0:
                raise ValueError("Invalid timing")
            report(name+" "+metric, times)


def cpu_ns():
    stats = resource.getrusage(resource.RUSAGE_CHILDREN)
    return int((stats.ru_utime + stats.ru_stime)*1e9)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    initial = pins()
    data = dict(revisions=initial, machine=host(), sources={f:digest(HERE/f) for f in SOURCES}, samples=[],
                proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Stack.lean"],text=True))
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        temp = Path(directory)
        files = {"hash":HERE.parents[1]/"workloads/hash.cairo"}
        for n in KERNELS:
            path = temp/f"sequence_{n}.cairo"
            path.write_text(kernel(n))
            files[str(n)] = path
        data["inputs"] = {name:digest(path) for name,path in files.items()}
        for arm in "ABBA":
            tree = TREES[arm]
            tools = drivers(tree)
            log = subprocess.check_output([tools["micro"]], cwd=tree, env=ENV, text=True)
            micro = {s.split()[0]: json.loads(s.split(" ",1)[1]) for s in log.splitlines()}
            programs = {}
            commands = {k:[tools["compiler"],"-s","-r",v] for k,v in files.items()}
            commands["starknet"] = [tools["project"], PROJECT, "--starknet"]
            for name, command in commands.items():
                path = temp/"program.sierra"
                with path.open("wb") as f:
                    start = time.perf_counter_ns(), cpu_ns()
                    subprocess.run(command, stdout=f, cwd=tree, env=ENV, check=True, timeout=300)
                    wall, cpu = time.perf_counter_ns()-start[0], cpu_ns()-start[1]
                programs[name] = dict(sha256=digest(path),bytes=path.stat().st_size,
                                      cpu_ns=cpu,wall_ns=wall)
            data["samples"].append(dict(arm=arm,micro=micro,programs=programs))
            print(arm, [round(median(micro[str(n)])/1e6,3) for n in SIZES], flush=True)
    if pins() != initial:
        raise ValueError("Build changed")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__ == "__main__":
    main()
