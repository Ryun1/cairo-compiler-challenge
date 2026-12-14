"""ABBA comparison of all active corelib tests, including all resource counters."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "flow"))

from measure import ENV, WORK, digest, diff, host, parse, revision

SKIP = sorted("core::test::print_test::" + name for name in
              ["test_println_macro", "test_prints", "test_print_macro"])


def counters(text):
    if sorted(re.findall(r"^test (\S+) \.\.\. ignored$", text, re.M)) != SKIP:
        raise ValueError("Unexpected skipped tests")
    marker = "test result: ok. 737 passed; 0 failed; 3 ignored; 0 filtered out;"
    if text.count(marker) != 1:
        raise ValueError("Wrong corelib result")
    return parse(text.replace(marker, marker.replace("3 ignored", "0 ignored")), 737)


def checksum(costs):
    return hashlib.sha256(json.dumps(costs, sort_keys=True).encode()).hexdigest()


def review(data):
    a = data["baseline"]
    if len(a) != 737 or data["ignored"] != SKIP:
        raise ValueError("Incomplete suite")
    b = {k:dict(v) for k,v in a.items()}
    changes = data["changes"]
    for name, field, old, new in changes:
        if b[name].get(field,0) != old or new < 0 or new == old:
            raise ValueError("Inconsistent delta")
        if new == 0 and field.startswith("builtin."):
            b[name].pop(field)
        else:
            b[name][field] = new
    expected = [list(row) for row in diff(a,b)]
    if sorted(expected) != sorted(changes):
        raise ValueError("Missing changes")
    if data["abba"] != [checksum(a), checksum(b), checksum(b), checksum(a)]:
        raise ValueError("Unstable counters")
    return changes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", default="typed")
    parser.add_argument("--candidate", default="guards")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use new path")
    trees = {"A":WORK/args.baseline, "B":WORK/args.candidate}
    binaries = {arm:t/"target/release/cairo-test" for arm,t in trees.items()}
    def pins():
        return {k:dict(**revision(t), binary=digest(binaries[k])) for k,t in trees.items()}
    initial = pins()
    samples = []
    for arm in "ABBA":
        text = subprocess.check_output([binaries[arm], "--print-resource-usage", "corelib"],
                                        text=True, cwd=trees[arm], env=ENV)
        samples.append(counters(text))
        print(arm, len(samples[-1]), flush=True)
    if pins() != initial:
        raise ValueError("Changed inputs")
    changes = [list(row) for row in diff(samples[0], samples[1])]
    data = dict(machine=host(), revisions=initial, ignored=SKIP,
                abba=list(map(checksum,samples)), baseline=samples[0], changes=changes)
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    for row in review(data):
        print(*row)


if __name__ == "__main__":
    main()
