"""Run the unmodified application suite on both fork versions. Retain every counter."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from challenge import WORK, host, revision
from judge import digest

PROJECT = "crates/cairo-lang-starknet/cairo_level_tests"
ENV = dict(os.environ, NO_COLOR="1", RAYON_NUM_THREADS="1")
COST = re.compile(r"^test (\S+) \.\.\. ok \(gas usage est\.: (\d+)\)\n"
                  r"    steps: (\d+)\n    memory holes: (\d+)"
                  r"(?:\n    builtins: \((.*)\))?(?:\n    syscalls: \((.*)\))?", re.M)


def parse(text, count):
    matches = COST.findall(text)
    if len(matches) != count or f"test result: ok. {count} passed; 0 failed; 0 ignored; 0 filtered out;" not in text:
        raise ValueError(f"Expected {count} successes, parsed {len(matches)}. {text[-500:]}")
    results = {}
    for name, gas, steps, holes, builtins, calls in matches:
        if name in results:
            raise ValueError("Duplicate test")
        row = dict(gas=int(gas), steps=int(steps), holes=int(holes))
        for prefix, data in [("builtin", builtins), ("syscall", calls)]:
            for k, v in json.loads("{" + data + "}").items():
                row[prefix + "." + k] = v
        results[name] = row
    return results


def diff(a, b):
    if a.keys() != b.keys():
        raise ValueError("Different tests")
    for name, old in a.items():
        new = b[name]
        for key in sorted(old.keys() | new.keys()):
            x, y = old.get(key, 0), new.get(key, 0)
            if x != y:
                if key.startswith("syscall."):
                    raise ValueError(f"Changed syscall count for {name} {key}")
                yield name, key, x, y


def verify(data):
    samples = data["samples"]
    if "".join(s["arm"] for s in samples) != "ABBA":
        raise ValueError("Wrong order")
    for i, j in [(0, 3), (1, 2)]:
        if samples[i] != samples[j]:
            raise ValueError("Unstable counters")
    return list(diff(samples[0]["vm"], samples[1]["vm"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh path")
    trees = {"A": WORK / "previous", "B": WORK / "candidate"}
    tools = {k: v / "target/release/cairo-test" for k, v in trees.items()}
    def pins():
        return {k: dict(**revision(v), tool=digest(tools[k])) for k, v in trees.items()}
    revisions = pins()
    samples = []
    for arm in "ABBA":
        results = {}
        for count, cmd in [(6, ["-s", HERE / "fees.cairo"]), (87, ["--starknet", PROJECT])]:
            text = subprocess.check_output([tools[arm], "--print-resource-usage", *cmd],
                                           text=True, cwd=trees[arm], env=ENV)
            results.update(parse(text, count))
        samples.append(dict(arm=arm, vm=results))
    if pins() != revisions:
        raise ValueError("Compiler changed")
    data = dict(samples=samples, machine=host(), source=digest(HERE / "fees.cairo"),
                revisions=revisions, proof=subprocess.check_output(
                    ["lean", "-DwarningAsError=true", HERE / "Flow.lean"], text=True))
    with args.output.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")
    for change in verify(data):
        print(*change)


if __name__ == "__main__":
    main()
