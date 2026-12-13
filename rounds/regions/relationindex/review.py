"""Machine-check relation slots and verify compiler, edit and allocation receipts."""
import argparse
from pathlib import Path
from statistics import median
import subprocess

import edits
import traffic
from edits import HERE, ROOTS, read
from traffic import cli

PARENT = "c19a91e9a11bd967f51ce2ab98855297bf63f1a9"
BASE = "8523b52b68321dec4034b011c0706bd1862981d3"
FINAL = "e44d7789dad1d1a2ab88a55961725afe48ba04b4"


def summary(rows, key, divisor):
    a, b = (median(x[key] for x in rows if x["arm"] == side) for side in "AB")
    wins = sum(rows[i][key] + rows[i+3][key] > rows[i+1][key] + rows[i+2][key]
               for i in range(0, 20, 4))
    return f"{a/divisor:.2f} → {b/divisor:.2f} ({100*(b/a-1):+.2f}%, {wins}/5)"


def compare(path, cumulative=False):
    prev = read(HERE.parent / "edgeflow/release/manifest.json")["revisions"]
    meta = cli.verify(path, (PARENT if cumulative else BASE, FINAL))
    revisions = meta["revisions"]
    for key in ("commit", "tree", "cargo_lock"):
        assert revisions["A"][key] == prev["A" if cumulative else "B"][key]
    assert revisions["B"]["tree"] == "fc516779ce274d2be7dd56404dedbea8cb5463ea"
    assert revisions["A"]["cargo_lock"] == revisions["B"]["cargo_lock"]
    if path.parent == HERE:
        assert revisions["A"] == prev["A" if cumulative else "B"]
    for name in (*cli.sources(), "starknet"):
        rows = read(path / (name + ".json"))["samples"]
        if name == "starknet":
            assert rows[0]["size"] == 87
        assert all(min(s["us"], s["rss_bytes"], s["wall"]) > 0 for s in rows)
        print("|", name, "|",
              " | ".join(summary(rows, k, d)
                         for k,d in (("us",1000),("rss_bytes",2**20),("wall",1000))), "|")
    return meta


def verify(folder):
    output = subprocess.check_output(["lean", "-M1000", "-DwarningAsError=true",
                                      HERE / "Relations.lean"], text=True)
    assert "sorryAx" not in output
    for name in ("empty", "unionOnly", "placed", "redirected", "insert", "redundant", "skip", "join"):
        assert f"Relations.{name}" in output
    main = compare(folder / "release")
    if (folder / "cumulative").is_dir():
        both = compare(folder / "cumulative", cumulative=True)
        assert both["revisions"]["B"] == main["revisions"]["B"]
    edits.review(folder / "editdata", main)
    traffic.review(folder / "traffic.json", main, read(folder / "editdata/manifest.json")["libs"])


def run(folder, cumulative):
    folder.mkdir(exist_ok=False)
    trees = {k: cli.WORK / v for k, v in ROOTS.items()}
    cli.run(folder / "release", trees)
    if cumulative:
        cli.run(folder / "cumulative", {"A": cli.WORK / "projection", "B": trees["B"]})
    edits.measure(folder / "editdata")
    traffic.measure(folder / "traffic.json")


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, help="fresh output directory (Darwin)")
    parser.add_argument("--cumulative", action="store_true", help="also run vs c19a91e9a")
    args = parser.parse_args()
    if args.run:
        run(args.run, args.cumulative)
    verify(args.run or HERE)


if __name__ == "__main__":
    main()
