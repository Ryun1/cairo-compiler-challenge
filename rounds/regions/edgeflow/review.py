"""Verify receipts and report ABBA medians and cycle direction."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import subprocess

from graphs import HERE, counts, paired, run as trace

BASE = "c19a91e9a11bd967f51ce2ab98855297bf63f1a9"
FINAL = "8523b52b68321dec4034b011c0706bd1862981d3"
ROOTS = {"A": paired.WORK / "projection", "B": paired.WORK / "edgeflow"}


def read(file):
    return json.loads(file.read_text())


def summary(samples, key, unit):
    a, b = (median(x[key] for x in samples if x["arm"] == side) for side in "AB")
    cycles = [samples[i:i + 4] for i in range(0, len(samples), 4)]
    faster = sum(p[key] + s[key] > q[key] + r[key] for p, q, r, s in cycles)
    assert a > 0 and b > 0
    return f"{a/unit:.2f} → {b/unit:.2f} ({100*(b/a-1):+.2f}%, {faster}/5)"


def check(folder, retrace):
    receipt = read(HERE / "graphs.json")
    assert receipt.keys() == paired.sources().keys()
    meta = paired.verify(folder, (BASE, FINAL))
    retained = read(HERE / "release" / "manifest.json")["revisions"]
    baseline = read(paired.HERE / "release" / "manifest.json")["revisions"]["B"]
    assert baseline == retained["A"]
    assert retained["A"]["cargo_lock"] == retained["B"]["cargo_lock"]
    for k in "AB":
        for name in ("commit", "tree", "cargo_lock"):
            assert retained[k][name] == meta["revisions"][k][name]
    if retrace:
        for k, root in ROOTS.items():
            assert paired.revision(root) == {name: meta["revisions"][k][name]
                                            for name in ("commit", "tree", "cargo_lock")}
            assert paired.digest(root / "target/release/cairo-compile") == meta["revisions"][k]["cli"]
        assert trace(ROOTS) == receipt
    for case in (*receipt, "starknet"):
        row = read(folder / (case + ".json"))
        copies = "—"
        if case != "starknet":
            graph = receipt[case]
            assert row["source"] == graph["source"]
            assert row["samples"][0]["sha256"] == graph["sierra"]
            phases = graph["phases"]
            assert phases and set(Counter(p["function"] for p in phases).values()) == {2}
            for phase in phases:
                assert phase["function"].startswith("input::input::")
                for key in ("inputs", "result"):
                    assert re.fullmatch("[a-f0-9]{64}", phase[key])
                assert phase["fanout"].get("0", 0) > 0
                assert all(k.isdecimal() and n > 0 for k, n in phase["fanout"].items())
            old, new, _ = counts(graph)
            copies = f"{old} → {new}"
        else:
            assert row["samples"][0]["size"] == 87
        print("|", case, "|", copies, "|",
              " | ".join(summary(row["samples"], key, unit)
                         for key, unit in (("us", 1000), ("rss_bytes", 2**20), ("wall", 1000))), "|")


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrace", action="store_true")
    parser.add_argument("--run", type=Path, help="fresh directory for a repeat on Darwin")
    args = parser.parse_args()
    output = subprocess.check_output(["lean", "-M1000", "-DwarningAsError=true",
                                      HERE / "Ownership.lean"], text=True)
    assert "sorryAx" not in output
    for name in ("distribute", "allPrefixes", "cost"):
        assert f"Ownership.{name}" in output
    if args.run:
        paired.run(args.run, ROOTS)
    check(args.run or HERE / "release", args.retrace or args.run)


if __name__ == "__main__":
    main()
