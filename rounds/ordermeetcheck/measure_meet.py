"""Run the same VM on both releases and independently execute their archived words."""

import argparse
import json
from collections import Counter
from pathlib import Path

from methods_meet import HERE, METHODS, bind, jobs, joins, replay, sources

# isort: split
from adverse import normalized
from compare_user import execute, load, store, verify
from compiled_pair import Compilation, image
from layouts import ensure

SUITE = Compilation(
    ("orderjoins", "72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3"),
    ("ordermeet", "172685f8e95b18e93fcb2f56ea1741b6d0eaebe6"),
    sources(),
    HERE / "programs.json.gz",
)


def summary(label, counters):
    print(label, json.dumps(dict(sorted(counters.items()))), flush=True)


def live(d, runner):
    path = HERE / "observations.json.gz"
    requests = jobs()
    if runner:
        fresh = execute(
            d,
            requests,
            runner / "runner",
            json.loads((runner / "receipt.json").read_text()),
        )
        if path.exists():
            ensure(fresh["runs"] == load(path)["runs"], "VM replay drift")
        else:
            store(path, fresh)
    rows = list(verify(d, requests, load(path)))
    ensure(len(rows) == len(requests), "missing outputs")
    results = {k: Counter() for k in METHODS}
    failures = Counter()
    for job, out, a, b in rows:
        method = job["method"].split("_")[0]
        s = results[method]
        if "panic" in out:
            label = out["panic"][0]
            failures[
                label.to_bytes((label.bit_length() + 7) // 8, "big").decode("ascii")
            ] += 1
            s["fault"] += 1
        s["cases"] += 1
        for metric in sorted(a.keys() | b.keys()):
            old, new = a.get(metric, 0), b.get(metric, 0)
            s[metric + "_A"] += old
            s[metric + "_B"] += new
            s[metric + "_higher"] += int(new > old)
            s[metric + "_lower"] += int(new < old)
        if job["id"].endswith("_i128.0"):
            print("i128.tie", method, a, b)
    for name, row in results.items():
        summary(name, row)
    summary("faults", failures)
    summary("live", sum(results.values(), Counter()))


def independent(d):
    stats = {k: Counter() for k in METHODS}
    with bind():
        for key in d["inputs"]:
            ty = key.split("_")[1]
            a, b = [image(d, k, key) for k in "AB"]
            left, right = [replay.bind(ty, m) for m in (a, b)]
            rows = list(joins.cases(ty))
            for name in METHODS:
                x, y = left[name], right[name]
                try:
                    same = normalized(a, x) == normalized(b, y)
                    counts, example = replay.compare(ty, name, x, y, rows, False)
                except Exception as exc:
                    raise ValueError(f"{name}_{ty}") from exc
                counts["same"] += int(same)
                stats[name].update(counts)
                if ty == "i128":
                    print(
                        "i128.words",
                        name,
                        counts["words_A"],
                        counts["words_B"],
                        example,
                        flush=True,
                    )
    for name, row in stats.items():
        summary(name, row)
    summary("independent", sum(stats.values(), Counter()))
    print(
        "module totals",
        [sum(len(m["words"]) for m in d["programs"][k].values()) for k in "AB"],
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=("capture", "live", "check", "independent"))
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    if args.operation == "capture":
        SUITE.build()
    elif args.operation == "independent":
        independent(SUITE.read())
    elif args.operation == "live":
        ensure(args.runner_dir is not None, "missing baseline runner")
        live(SUITE.read(), args.runner_dir.resolve())
    else:
        live(SUITE.read(), None)
