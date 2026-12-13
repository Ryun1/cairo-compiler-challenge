"""ABBA contract edits with a complete project snapshot per submission."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess

from measure import ENV, HERE, WORK, digest, host, revision


def review(data):
    if data["source"] != digest(HERE/"refresh.rs"):
        raise ValueError("Changed source")
    counts = set()
    for mode in ["disk", "buffers"]:
        rows = [s for s in data["samples"] if s["mode"] == mode]
        if "".join(s["arm"] for s in rows) != "ABBA":
            raise ValueError("Missing ABBA")
        for row in rows:
            counts.add(row["files"])
            before = row["submission_ns"]
            after = row["diagnostics_inclusive_ns"]
            if len(before) != 32 or len(after) != 32 or not all(0 < x < y for x, y in zip(before, after)):
                raise ValueError("Invalid or incomplete edit timing")
        for field in ["submission_ns", "diagnostics_inclusive_ns"]:
            times = [median(s[field]) / 1e6 for s in rows]
            print(mode, field, *(round(t, 3) for t in times),
                  round((times[0] + times[3]) / (times[1] + times[2]), 2))
    if len(counts) != 1 or min(counts) < 2 or len(data["samples"]) != 8:
        raise ValueError("Different projects")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    tree = WORK/"refresh"
    driver = WORK/"refresh-driver"
    def pins():
        return dict(source=digest(HERE/"refresh.rs"), driver=digest(driver), revision=revision(tree))
    initial = pins()
    if args.output.exists():
        raise ValueError("Use a new path")
    samples = []
    for mode in ["disk", "buffers"]:
        for arm in "ABBA":
            output = subprocess.check_output([driver, arm, mode], cwd=tree, text=True, env=ENV)
            samples.append(dict(arm=arm, mode=mode, **json.loads(output)))
            print(mode, arm, median(samples[-1]["diagnostics_inclusive_ns"]) / 1e6, flush=True)
    if pins() != initial:
        raise ValueError("Changed build")
    data = dict(**initial, samples=samples, machine=host())
    with args.output.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    review(data)


if __name__ == "__main__":
    main()
