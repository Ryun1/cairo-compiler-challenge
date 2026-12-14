"""Interleave both releases and replay numeric Sierra against the earlier adverse examples."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from fixtures import cases, fees

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "translatedcheck"
sys.path.insert(1, str(PRIOR))
import run_translated as previous
from laws import CASES, TYPES, jobs, workloads
from prove_translated import prove

# isort: split
from compare_user import execute, load, store, verify
from compiled_pair import Compilation, image
from layouts import ensure
from linear_sierra import Linear
from replay_order import Root
from residual import matching

PROGRAMS = previous.INPUTS | {
    k: (HERE / (k + ".cairo")).read_text() for k in ("observables", "fees")
}
SUITE = Compilation(
    previous.SUITE.candidate,
    ("coincident", "2f09588f8caef372d0940e761300e14e2f311162"),
    PROGRAMS,
    HERE / "programs.json.gz",
)


def agree(data):
    old = previous.SUITE.read()
    ensure(old["revisions"]["B"] == data["revisions"]["A"], "baseline revision drift")
    for module in old["inputs"]:
        ensure(
            image(old, "B", module) == image(data, "A", module), "baseline image drift"
        )
    return old


def tie(raw):
    # The two in-range additions and any following comparisons are
    # nonzero TestLessThan branches on this exact input.
    key = "checks_i128"
    j = Linear(raw, "i128").abi.function(f"{key}::{key}::backadd_i128").ordinal
    start, end = [entry[2] for entry in raw["entries"][j : j + 2]]
    code = Root(raw).code
    pc = start
    steps = 0
    tests = []
    bumps = []
    while pc < end:
        op = code[pc]
        steps += 1
        if op.flags == 8331:
            ensure(len(tests) in (2, 3), "missing checked operation")
            return steps, tests, bumps
        if op.flags == 1031:
            bumps.append((pc - start, op.imm))
        if op.flags == 2566:
            tests.append(pc - start)
            ensure(op.imm > 0, "unexpected backward jump")
            pc += op.imm
        else:
            ensure(op.flags not in (4356, 262, 518), "unexpected control flow")
            pc += op.length
    raise ValueError("missing return")


def static(data):
    for arm in "AB":
        counts = Counter()
        for t in TYPES:
            module = "checks_" + t
            g = Linear(image(data, arm, module), t, both_tags=False)
            for name in CASES:
                result = g.root(f"{module}::{module}::{name}_{t}", "abcd")
                counts[name] += matching(result)
        print("remaining", arm, dict(+counts))
    for module in data["inputs"]:
        print(
            "words", module, *[len(data["programs"][k][module]["words"]) for k in "AB"]
        )


def measure(data, old, runner):
    requests = jobs() + list(workloads())
    vectors = requests + list(cases()) + list(fees())
    path = HERE / "observations.json.gz"
    if runner:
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
    prior = load(PRIOR / "observations.json.gz")
    now = load(path)
    for key in old["inputs"]:
        ensure(
            now["runs"]["A"][key] == prior["runs"]["B"][key], "baseline resource drift"
        )
    regressions = {}
    for job, _, a, b in verify(old, requests, prior):
        if b["steps"] > a["steps"]:
            regressions[job["id"]] = a["steps"]
    ensure(len(regressions) == 1870, "missing prior regressions")
    group = defaultdict(Counter)
    fixes = Counter()
    for job, obs, a, b in verify(data, vectors, now):
        name = job["method"].split("_")[0]
        s = group[name]
        s["cases"] += 1
        s["panic"] += int("panic" in obs)
        key = job["id"]
        if key in regressions:
            steps = regressions.pop(key)
            fixes[
                "faster"
                if b["steps"] < steps
                else "same"
                if b["steps"] == steps
                else "slower"
            ] += 1
        if key == "backadd_i128.8":
            ensure(job["args"][:3] == [-(1 << 127), -(1 << 127), 0], "wrong tie")
            for arm, metrics in zip("AB", (a, b), strict=True):
                steps, tests, bumps = tie(image(data, arm, "checks_i128"))
                ensure(steps == metrics["steps"], "step mismatch")
                print("tie", arm, "tests", tests, "AP bumps", bumps, metrics)
        if name == "quotes":
            print(key, json.dumps([a, b], sort_keys=True))
        for metric in a.keys() | b.keys():
            left, right = a.get(metric, 0), b.get(metric, 0)
            s[metric + "_A"] += left
            s[metric + "_B"] += right
            s[metric + "_increase"] += int(right > left)
            s[metric + "_decrease"] += int(right < left)
    ensure(not regressions, "not all regressions replayed")
    for name, row in sorted(group.items()):
        print(name, json.dumps(row, sort_keys=True))
    print("adverse cases", dict(fixes))
    print(
        "prior arithmetic",
        json.dumps(sum((group[k] for k in CASES), Counter()), sort_keys=True),
    )
    print("all", json.dumps(sum(group.values(), Counter()), sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("capture", "check", "live", "prove"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    if args.command == "capture":
        agree(SUITE.build())
    else:
        d = SUITE.read()
        old = agree(d)
        static(d)
        if args.command == "prove":
            prove(d)
        else:
            if args.command == "live":
                ensure(args.runner_dir is not None, "missing runner")
            measure(
                d, old, args.runner_dir.resolve() if args.command == "live" else None
            )
