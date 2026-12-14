"""Emit and compare two releases on the same VM with typed host expectations."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from laws import HERE, TYPES, jobs, source, workloads

# isort: split
from compare_user import execute, load, store, verify
from compiled_pair import Compilation
from layouts import ensure

INPUTS = {"checks_" + t: source(t) for t in TYPES}
INPUTS["schedule"] = (HERE / "schedule.cairo").read_text()
SUITE = Compilation(
    ("ordermeet", "172685f8e95b18e93fcb2f56ea1741b6d0eaebe6"),
    ("translated", "4c02e13a8e3e4e784dbc555b6646dffab5b1f04a"),
    INPUTS,
    HERE / "programs.json.gz",
)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=("capture", "live", "check"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    if args.operation == "capture":
        SUITE.build()
        return
    d = SUITE.read()
    out = HERE / "observations.json.gz"
    vectors = jobs() + list(workloads())
    if args.operation == "live":
        directory = args.runner_dir.resolve()
        vm = execute(
            d,
            vectors,
            directory / "runner",
            json.loads((directory / "receipt.json").read_text()),
        )
        if out.exists():
            ensure(vm["runs"] == load(out)["runs"], "VM drift")
        else:
            store(out, vm)
    receipts = load(out)
    methods = defaultdict(Counter)
    faults = defaultdict(Counter)
    for job, value, a, b in verify(d, vectors, receipts):
        method = job["method"].split("_")[0]
        key = job["id"]
        if method == "roster":
            print(key, a, b)
        if "panic" in value:
            (tag,) = value["panic"]
            text = tag.to_bytes((tag.bit_length() + 7) // 8, "big").decode("ascii")
            faults[method][text] += 1
        s = methods[method]
        s["cases"] += 1
        s["fault"] += int("panic" in value)
        for k in set(a) | set(b):
            old, new = a.get(k, 0), b.get(k, 0)
            s[k + "_A"] += old
            s[k + "_B"] += new
            s[k + "_higher"] += int(new > old)
            s[k + "_lower"] += int(new < old)
    print("faults", json.dumps(faults, sort_keys=True))
    for name, row in methods.items():
        print(name, json.dumps(row, sort_keys=True))
    del methods["roster"]
    print("checks", json.dumps(sum(methods.values(), Counter()), sort_keys=True))
    for module in d["inputs"]:
        print(module, "words", *[len(d["programs"][k][module]["words"]) for k in "AB"])


if __name__ == "__main__":
    main()
