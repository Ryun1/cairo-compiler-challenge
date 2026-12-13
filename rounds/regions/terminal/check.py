"""Verify terminal-projection semantics, timings, and resource controls."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from diagnostics import HERE, TREES, check, cli, edits, measure
sys.path.insert(0, str(HERE.parent / "relationindex"))
import review as relation_index
import traffic

sys.path.insert(0, str(HERE.parent / "edgeflow"))
import graphs
import core

BASE = "e44d7789dad1d1a2ab88a55961725afe48ba04b4"
FINAL = "7a04018142a544f7dd3d93b1f424b60361d8043f"

def digests(traces):
    return {name: hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
            for name, row in traces.items()}


def verify(folder, retrace=False, *, pair=(BASE, FINAL), names=TREES):
    output = subprocess.check_output(["lean", "-M1000", "-DwarningAsError=true",
                                      HERE / "Terminal.lean"], text=True)
    assert "sorryAx" not in output
    for name in ("reaches", "split", "unchanged", "terminal"):
        assert f"Terminal.{name}" in output
    meta = cli.verify(folder / "release", pair)
    prev = edits.read(HERE.parent / "relationindex/release/manifest.json")["revisions"]["B"]
    if folder == HERE:
        assert meta["revisions"]["A"] == prev
    assert meta["revisions"]["A"]["cargo_lock"] == meta["revisions"]["B"]["cargo_lock"]
    for name in (*cli.sources(), "starknet"):
        rows = edits.read(folder / "release" / (name + ".json"))["samples"]
        if name == "starknet":
            assert rows[0]["size"] == 87
        print("|", name, "|",
              " | ".join(relation_index.summary(rows, k, d)
                         for k,d in (("us",1000),("rss_bytes",2**20),("wall",1000))), "|")
    controls = edits.read(folder / "core.json")
    assert not core.review(controls)
    for arm in names:
        assert all(v == meta["revisions"][arm][k] for k, v in controls["revisions"][arm].items())
    assert controls["baseline"] == edits.read(cli.HERE / "core.json")["baseline"]
    check(folder / "diagnostics.json", meta)
    traces = edits.read(HERE.parent / "edgeflow/graphs.json")
    assert edits.read(folder / "traces.json") == digests(traces)
    if retrace:
        trees = {k: cli.WORK / name for k, name in names.items()}
        for k, tree in trees.items():
            assert cli.digest(tree / "target/release/cairo-compile") == meta["revisions"][k]["cli"]
        assert graphs.run(trees) == traces
    edits.review(folder / "editdata", meta)
    traffic.review(folder / "traffic.json", meta, edits.read(folder / "editdata/manifest.json")["libs"])


def run(folder, *, pair=(BASE, FINAL), names=TREES):
    folder.mkdir(exist_ok=True)
    trees = {k: cli.WORK / name for k, name in names.items()}
    # Both clients share one mutable checkout configuration.
    initial = edits.ROOTS.copy()
    try:
        edits.ROOTS.update(names)
        assert edits.ROOTS == traffic.ROOTS == names
        traffic.measure(folder / "traffic.json")
        cli.run(folder / "release", trees)
        pins = cli.verify(folder / "release", pair)
        edits.measure(folder / "editdata")
    finally:
        edits.ROOTS.update(initial)
    measure(folder / "diagnostics.json", pins, names)
    traces = graphs.run(trees)
    with (folder / "traces.json").open("x") as fp:
        json.dump(digests(traces), fp, indent=2, sort_keys=True)
        fp.write("\n")
    subprocess.run([sys.executable, HERE.parents[1] / "flow/core.py", folder / "core.json",
                    "--baseline", names["A"], "--candidate", names["B"]], check=True)


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, help="fresh receipt folder (Darwin)")
    parser.add_argument("--retrace", action="store_true")
    args = parser.parse_args()
    if args.run:
        run(args.run)
    verify(args.run or HERE, args.retrace)


if __name__ == "__main__":
    main()
