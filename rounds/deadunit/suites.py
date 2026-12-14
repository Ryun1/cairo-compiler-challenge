"""Verify archived release counters for the enlarged 738-case core suite."""

import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "flow"))
import core


def check():
    application = json.loads((HERE / "app.json").read_text())
    standard = json.loads((HERE / "core.json").read_text())
    bench = runpy.run_path(str(HERE.parent / "language/examples.py"))["bench"]
    bench.review(application)
    changes = core.review(standard)
    expected = {
        "A": "929846111cfb9d0155c84fe78bb58f143d1dc73a",
        "B": "2b4856ffde5ce63e2dbf45dac11ddb9a075cdeeb",
    }
    if (
        not application["application"]
        or application["revisions"] != standard["revisions"]
        or {k: v["commit"] for k, v in standard["revisions"].items()} != expected
    ):
        raise ValueError("incorrect release")
    baseline = application["samples"][0]["vm"]
    if sum(k.startswith("cairo_level_tests::") for k in baseline) != 87:
        raise ValueError("missing Starknet tests")
    print("core", len(standard["baseline"]), "changes", len(changes))
    print(
        "language and Starknet",
        len(baseline),
        "changes",
        len(bench.verify(application)),
    )


if __name__ == "__main__":
    check()
