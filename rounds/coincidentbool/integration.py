"""Check explicit after-merge behavior against the original and standalone images."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "coincident"
sys.path.insert(1, str(PREVIOUS))
from gate import CASES, PROGRAMS, SUITE, TYPES, jobs, matching

# isort: split
from compare_user import execute, load, store, verify
from compiled_pair import capture, image
from layouts import ensure
from linear_sierra import Linear
from prove_translated import check_lines, obligations, recover
from source_pair import check_images, compile_pair

CANDIDATE = ("solstice", "929846111cfb9d0155c84fe78bb58f143d1dc73a")
SOURCES = {m: v for m, v in PROGRAMS.items() if m.startswith("checks_")}


def prove(data):
    # CLI-only captures have the same Sierra but no assembled offsets.
    # Use the identical front-end proof generator without sizing methods.
    claims, paths = recover(data)
    goals = dict(obligations(claims))
    preface = (
        HERE.parent / "translatedcheck/Arithmetic.lean"
    ).read_text() + "\nset_option maxHeartbeats 4000000\n"
    keys = list(goals)
    for i in range(0, len(keys), 12):
        labels = keys[i : i + 12]
        check_lines(
            preface + "".join(goals[k] for k in labels),
            set(labels) | {"Arithmetic.near", "Arithmetic.modulo"},
        )
    print(
        "paths",
        {k: sum(v for (arm, _, _), v in paths.items() if arm == k) for k in "AB"},
        "identities",
        len(goals),
    )


def check(data, old):
    check_images(data)
    ensure(data["revisions"]["A"] == old["revisions"]["A"], "changed baseline")
    ensure(data["revisions"]["B"]["commit"] == CANDIDATE[1], "wrong candidate")
    ensure(data["inputs"] == SOURCES, "changed sources")
    for module in SOURCES:
        for feature in ("sierra", "named", "casm"):
            ensure(
                image(data, "A", module)[feature] == image(old, "A", module)[feature],
                "changed baseline image",
            )
    for k, pair, arm in (
        ("translated", old, "A"),
        ("coincident", old, "B"),
        ("integrated", data, "B"),
    ):
        left = Counter()
        for t in TYPES:
            key = "checks_" + t
            g = Linear(image(pair, arm, key), t, both_tags=False)
            for name in CASES:
                node = g.root(f"{key}::{key}::{name}_{t}", "abcd")
                left[name] += matching(node)
            if t == "i128":
                a, b = [
                    g.abi.function(f"{key}::{key}::{name}_{t}").ordinal
                    for name in ("backright", "tagged")
                ]
                for label in (
                    "_eq",
                    "_overflowing_sub_impl",
                    "bool_not_impl",
                    "enum_match",
                ):
                    print(
                        k,
                        label,
                        sum(
                            op.startswith(t + label if label.startswith("_") else label)
                            for op, _, _ in g.code[
                                g.entries[f"F{a}"] : g.entries[f"F{b}"]
                            ]
                        ),
                    )
        print(k, "remaining equal tails", dict(+left))


def run(data, old, runner):
    keep = {"backright", "backadd", "backsub", "tagged", "wrapped", "lost"}
    calls = [j for j in jobs() if j["method"].split("_")[0] in keep]
    path = HERE / "observations.json.gz"
    if runner is not None:
        result = execute(
            data,
            calls,
            runner / "runner",
            json.loads((runner / "receipt.json").read_text()),
        )
        if path.exists():
            ensure(result["runs"] == load(path)["runs"], "live call mismatch")
        else:
            store(path, result)
    prior = load(PREVIOUS / "observations.json.gz")
    wanted = {j["id"] for j in calls}
    baseline = {
        j["id"]: (v, x, y)
        for j, v, x, y in verify(old, prior["requests"], prior)
        if j["id"] in wanted
    }
    ensure(baseline.keys() == wanted, "missing standalone results")
    groups = {k: Counter() for k in sorted(keep)}
    for job, val, a, b in verify(data, calls, load(path)):
        name = job["method"].split("_")[0]
        key = job["id"]
        prior_val, x, m = baseline[key]
        ensure((val, a) == (prior_val, x), "change to historical evidence")
        if key in ("backright_i128.0", "backright_i128.8", "backright_i128.16"):
            print(key, val, a, m, b)
        s = groups[name]
        s["n"] += 1
        s["faults"] += int("panic" in val)
        for metric in a.keys() | m.keys() | b.keys():
            s[metric + "_original"] += a.get(metric, 0)
            s[metric + "_standalone"] += m.get(metric, 0)
            s[metric + "_combined"] += b.get(metric, 0)
            s[metric + "_higher"] += int(b.get(metric, 0) > m.get(metric, 0))
            s[metric + "_lower"] += int(b.get(metric, 0) < m.get(metric, 0))
    print(json.dumps(groups, sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("capture", "live", "check", "prove"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    path = HERE / "programs.json.gz"
    prior = SUITE.read()
    if args.action == "capture":
        fresh = compile_pair(
            capture.WORK / SUITE.baseline[0], capture.WORK / CANDIDATE[0], SOURCES
        )
        if path.exists():
            ensure(fresh == load(path), "changed capture")
        else:
            store(path, fresh)
    data = load(path)
    check(data, prior)
    if args.action == "prove":
        prove(data)
    elif args.action != "capture":
        run(data, prior, args.runner_dir.resolve() if args.action == "live" else None)
