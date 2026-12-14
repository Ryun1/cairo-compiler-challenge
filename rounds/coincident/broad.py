"""Recheck interleaved core, arithmetic, language and contract measurements."""

import argparse
import contextlib
import io
import json
import runpy
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = {
    "core": "uporder/corelib.py",
    "plus": "translated/unsigned.py",
    "minus": "translated/signed.py",
    "earlier": "orderjoins/fixtures.py",
    "meet": "ordermeet/fixtures.py",
    "app": "language/examples.py",
}


def verify(folder):
    revisions = None
    for name, source in SOURCES.items():
        data = json.loads((folder / f"{name}.json").read_text())
        if revisions is None:
            revisions = data["revisions"]
            if [revisions[k]["commit"] for k in "AB"] != [
                "4c02e13a8e3e4e784dbc555b6646dffab5b1f04a",
                "2f09588f8caef372d0940e761300e14e2f311162",
            ]:
                raise ValueError("unexpected revision")
        elif data["revisions"] != revisions:
            raise ValueError("compiler changed")
        module = runpy.run_path(str(HERE.parent / source))
        if name == "core":
            changes = module["review"](data)
            baseline = data["baseline"]
        else:
            bench = module["bench"]
            with contextlib.redirect_stdout(io.StringIO()):
                bench.review(data)
            changes = bench.verify(data)
            baseline = data["samples"][0]["vm"]
            if data["application"] != (name == "app"):
                raise ValueError("application flag mismatch")
        summary = Counter(
            f"{field}_{'rise' if new > old else 'fall'}"
            for _, field, old, new in changes
        )
        print(
            name, len(baseline), "changed", len({c[0] for c in changes}), dict(summary)
        )
        if name == "app":
            tests = {k for k in baseline if k.startswith("cairo_level_tests::")}
            if len(tests) != 87:
                raise ValueError("missing contract tests")
            print(
                "contracts", len(tests), "changed", len({c[0] for c in changes} & tests)
            )


def capture(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in SOURCES.items():
        command = [
            sys.executable,
            str(HERE.parent / source),
            str(folder / f"{name}.json"),
            "--baseline",
            "translated",
            "--candidate",
            "coincident",
        ]
        if name == "app":
            command.append("--application")
        subprocess.run(command, check=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capture", type=Path, help="fresh output directory")
    args = cli.parse_args()
    if args.capture is not None:
        capture(args.capture)
    verify(args.capture or HERE)
