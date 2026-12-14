"""Compare the isolated unit-tail change with the integrated release."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from vectors import controls, quotes

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "coincidentbool"))
import integration as parent

# isort: split
from compare_user import execute, load, store, verify
from compiled_pair import capture, image
from gate import CASES, TYPES, jobs, matching
from layouts import ensure
from linear_sierra import Linear
from source_pair import check_images, compile_pair

CANDIDATE = ("deadunit", "2b4856ffde5ce63e2dbf45dac11ddb9a075cdeeb")
SOURCES = parent.SOURCES | {"observed": (HERE / "observed.cairo").read_text()}


def validate(data):
    check_images(data)
    prior = load(parent.HERE / "programs.json.gz")
    check_images(prior)
    ensure(data["inputs"] == SOURCES, "source drift")
    ensure(data["revisions"]["A"] == prior["revisions"]["B"], "baseline drift")
    ensure(data["revisions"]["B"]["commit"] == CANDIDATE[1], "wrong candidate")
    for key in parent.SOURCES:
        ensure(image(data, "A", key) == image(prior, "B", key), "baseline method drift")
    for arm in "AB":
        tails = Counter()
        for t in TYPES:
            module = "checks_" + t
            code = Linear(image(data, arm, module), t, both_tags=False)
            for name in CASES:
                entry = f"{module}::{module}::{name}_{t}"
                expr = code.root(entry, "abcd")
                tails[name] += matching(expr)
            if t == "i128":
                lo, hi = [
                    code.abi.function(f"{module}::{module}::{name}_{t}").ordinal
                    for name in ("backright", "tagged")
                ]
                ops = code.code[code.entries[f"F{lo}"] : code.entries[f"F{hi}"]]
                print(
                    arm,
                    "i128",
                    Counter(
                        k
                        for k, _, _ in ops
                        if k.startswith(("i128_", "bool_not_impl", "enum_match"))
                    ),
                )
        print(arm, "residual", dict(+tails))


def compare(data, runner):
    corpus = jobs() + list(controls()) + list(quotes())
    path = HERE / "observations.json.gz"
    if runner:
        records = execute(
            data,
            corpus,
            runner / "runner",
            json.loads((runner / "receipt.json").read_text()),
        )
        if path.exists():
            ensure(records["runs"] == load(path)["runs"], "changed VM captures")
        else:
            store(path, records)
    prior = load(parent.HERE / "programs.json.gz")
    evidence = load(parent.HERE / "observations.json.gz")
    previous = {
        j["id"]: (v, b) for j, v, _, b in verify(prior, evidence["requests"], evidence)
    }
    result = defaultdict(Counter)
    for job, value, a, b in verify(data, corpus, load(path)):
        name = job["method"].split("_")[0]
        if job["id"] in previous:
            ensure((value, a) == previous.pop(job["id"]), "changed baseline costs")
        if job["id"] == "backright_i128.8" or (
            name == "net" and job["id"].endswith("1024")
        ):
            print(job["id"], a, b)
        group = result["fee" if job["module"] == "observed" and name == "net" else name]
        group["rows"] += 1
        group["faults"] += int("panic" in value)
        for metric in a.keys() | b.keys():
            x, y = a.get(metric, 0), b.get(metric, 0)
            group[metric + "_A"] += x
            group[metric + "_B"] += y
            group[metric + "_higher"] += int(y > x)
            group[metric + "_lower"] += int(y < x)
    ensure(not previous, "missed historical rows")
    print("net", json.dumps(sum(result.values(), Counter()), sort_keys=True))
    print("groups", json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("capture", "prove", "live", "check"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    path = HERE / "programs.json.gz"
    if args.action == "capture":
        fresh = compile_pair(
            capture.WORK / parent.CANDIDATE[0], capture.WORK / CANDIDATE[0], SOURCES
        )
        if path.exists():
            ensure(fresh == load(path), "changed capture")
        else:
            store(path, fresh)
    data = load(path)
    validate(data)
    if args.action == "prove":
        parent.prove(data)
    elif args.action != "capture":
        compare(data, args.runner_dir.resolve() if args.action == "live" else None)
