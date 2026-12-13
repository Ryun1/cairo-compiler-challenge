"""Compare exact diagnostics from full replacement, changed imports and warm edits."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess

from measure import HERE, WORK, ENV, digest, host, revision

TREES = {"A": WORK/"meet", "B": WORK/"diagnostics"}
MODES = ["buffers","disk","unmanaged"]


def pins():
    return {a:dict(**revision(t), tools={k:digest(WORK/(t.name+"-"+k)) for k in ["edit","refresh"]})
            for a,t in TREES.items()}


def review(data):
    for mode in MODES:
        rows = [s for s in data["samples"] if s["mode"] == mode]
        if "".join(r["arm"] for r in rows) != "ABBA"*data["cycles"]:
            raise ValueError("Incomplete ABBA")
        expected = {"contract"} if mode != "unmanaged" else {"contracts/hello_starknet.cairo","utils.cairo"}
        if any(set(r["ns"]) != expected for r in rows):
            raise ValueError("Wrong edit targets")
        for file in sorted(expected):
            times = [r["ns"][file] for r in rows]
            if any(len(t) != 32 or min(t) <= 0 for t in times):
                raise ValueError("Incomplete timings")
            results = [median(t)/1e6 for t in times]
            ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(results[j::4] for j in range(4)))]
            print(mode, file, *(round(median(results[j::4]),2) for j in range(4)),
                  round(median(ratios),3), sum(r>1 for r in ratios),"/",len(ratios))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--cycles", type=int, default=3)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new path")
    initial = pins()
    data = dict(machine=host(), revisions=initial, cycles=args.cycles,
                sources={f:digest(HERE/f) for f in ["edit.rs","refresh.rs","diagnostics.py"]},
                samples=[])
    for cycle in range(args.cycles):
        for mode in MODES:
            for arm in "ABBA":
                tree = TREES[arm]
                if mode == "unmanaged":
                    text = subprocess.check_output([WORK/(tree.name+"-edit"), "disk"], cwd=tree, env=ENV, text=True)
                    times = {s.split()[0]:json.loads(s.split(" ",1)[1]) for s in text.splitlines()}
                else:
                    text = subprocess.check_output([WORK/(tree.name+"-refresh"), "B", mode], cwd=tree, env=ENV, text=True)
                    row = json.loads(text)
                    if row["files"] != 215:
                        raise ValueError("Project changed")
                    times = dict(contract=row["diagnostics_inclusive_ns"])
                data["samples"].append(dict(mode=mode,arm=arm,ns=times))
                print(cycle,mode,arm,[round(median(v)/1e6,3) for v in times.values()],flush=True)
        if pins() != initial:
            raise ValueError("Changed build")
    with args.output.open("x") as out:
        json.dump(data,out,indent=2,sort_keys=True)
        out.write("\n")
    review(data)


if __name__ == "__main__":
    main()
