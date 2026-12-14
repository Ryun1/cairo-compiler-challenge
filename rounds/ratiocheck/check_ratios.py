"""Capture real CASM and replay each method via a shared baseline VM."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from ratios import CASES, HERE, MODULE, jobs, source

sys.path[1:1] = [str(HERE.parent / p) for p in ("userreplay", "joinordercheck")]
from compare_user import execute, load, store, verify
from compiled_pair import Compilation, image
from layouts import Module, ensure

SUITE = Compilation(
    ("meridian", "482fea4d1d22856919776b4846aa75bc0b1a82f9"),
    ("solstice", "929846111cfb9d0155c84fe78bb58f143d1dc73a"),
    {MODULE: source()},
    HERE / "programs.json.gz",
)


def method(raw, name):
    index = Module(raw).function(f"{MODULE}::{MODULE}::{name}").ordinal
    start = raw["entries"][index][2]
    end = (
        raw["entries"][index + 1][2]
        if index + 1 < len(raw["entries"])
        else len(raw["words"])
    )
    return start, end


def inspect(data):
    for arm in "AB":
        raw = image(data, arm, MODULE)
        names = Counter()
        for name, case in CASES.items():
            i, j = method(raw, name)
            names[case.stages, case.mode, j - i] += 1
        print(arm, len(raw["words"]), dict(names))


def run(data, runner):
    vectors = list(jobs())
    path = HERE / "observations.json.gz"
    if runner is not None:
        result = execute(
            data,
            vectors,
            runner / "runner",
            json.loads((runner / "receipt.json").read_text()),
        )
        if path.exists():
            ensure(result["runs"] == load(path)["runs"], "VM transcript drift")
        else:
            store(path, result)
    counts = Counter()
    metrics = Counter()
    for job, out, a, b in verify(data, vectors, load(path)):
        case = CASES[job["method"]]
        tag = "panic" if "panic" in out else "none" if out["ok"] is None else "value"
        counts[case.stages, tag] += 1
        for k in a.keys() | b.keys():
            x, y = a.get(k, 0), b.get(k, 0)
            if x != y:
                metrics[k, "higher" if x < y else "lower"] += 1
    print("rows", sum(counts.values()), dict(sorted(counts.items())))
    print("changes", dict(sorted(metrics.items())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=("capture", "live", "check"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    if args.operation == "capture":
        inspect(SUITE.build())
    else:
        data = SUITE.read()
        inspect(data)
        run(data, args.runner_dir.resolve() if args.operation == "live" else None)
