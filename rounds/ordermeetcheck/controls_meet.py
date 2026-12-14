"""Repeat the five retained public workloads, checking against the last candidate as well."""

import argparse
import json
from pathlib import Path

from measure_meet import SUITE

# isort: split
from compare_user import HERE, digest, execute, load, summarize, verify
from host_runner import capture
from inputs_user import suite
from layouts import ensure
from source_pair import compile_pair
from vectors_user import vectors


def controls(runner):
    original = suite().read()
    receipt = load(HERE / "observations.json.gz")
    requests = vectors()
    list(verify(original, requests, receipt))
    ensure(original["revisions"]["B"]["commit"] == SUITE.baseline[1], "baseline")
    fresh = compile_pair(
        capture.WORK / SUITE.baseline[0],
        capture.WORK / SUITE.candidate[0],
        original["inputs"],
    )
    ensure(fresh["revisions"] == SUITE.read()["revisions"], "compiler change")
    for key in fresh["inputs"]:
        for feature in ("sierra", "casm"):
            ensure(
                fresh["programs"]["A"][key][feature]
                == original["programs"]["B"][key][feature],
                "baseline drift",
            )
    vm = execute(
        fresh,
        requests,
        runner / "runner",
        json.loads((runner / "receipt.json").read_text()),
    )
    rows = list(verify(fresh, requests, vm))
    ensure(receipt["runs"]["B"] == vm["runs"]["A"], "different runner results")
    print("transcripts", [digest(vm["runs"][k]) for k in "AB"])
    print("compiler samples", fresh["samples"])
    print(json.dumps(summarize(rows), sort_keys=True))
    print("cases", len(rows), "unchanged resources", sum(a == b for _, _, a, b in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner-dir", type=Path, required=True)
    controls(parser.parse_args().runner_dir.resolve())
