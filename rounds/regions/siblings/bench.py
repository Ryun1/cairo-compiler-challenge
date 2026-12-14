"""Paired parser, whole compiler, editor, diagnostics and execution checks."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "contracts"))
import measure_size as contracts
from measure_size import cli, core, cycle, diagnostics, link, maps, read, save, staking_setup
import edits
import volume

BASE = "c3f906e732490ca24d428932a6f84f23cef27417"
FINAL = "dbba0a6678b1ccd8ff2ec56ecb78797cc4b216fe"
NAMES = {"A": "confluence", "B": "siblingindex"}
TREES = {k: cycle.WORK / name for k, name in NAMES.items()}
CASES = {
    "small": [4, 4, 512],
    "threshold": [18, 9, 128],
    "repeated": [8192, 4, 1],
    "mixed": [8192, 1024, 1],
    "unique_512": [512, 512, 8],
    "unique_2048": [2048, 2048, 2],
    "unique_8192": [8192, 8192, 1],
    "unique_32768": [32768, 32768, 1],
}


def configure():
    contracts.TREES = TREES
    volume.TREES, volume.BASE, volume.FINAL = TREES, BASE, FINAL
    edits.ROOTS = NAMES


def sources():
    return {s: cycle.digest(HERE / s) for s in
            ("bench.py", "sibling.rs", "../contracts/client.rs", "../contracts/link.py",
             "../contracts/measure_size.py", "../contracts/volume.py",
             "../../forwarding/measure_projection.py")}


def parser(path, meta):
    data = dict(**meta, cases=CASES, libs={}, binaries={}, samples={})
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        temp = Path(tmp)
        for arm, tree in TREES.items():
            data["libs"][arm] = link(tree, temp / arm, driver=HERE / "sibling.rs",
                                     extra={"cairo_lang_parser", "cairo_lang_syntax", "cairo_lang_runner", "sha2"})
            data["binaries"][arm] = cycle.digest(temp / arm)
        for case, args in CASES.items():
            rows = []
            for arm in "ABBA"*5:
                text = subprocess.check_output([temp / arm, *map(str, args)], cwd=TREES[arm],
                                               text=True, env=cycle.ENV, timeout=180)
                total, children, sha = text.split()
                row = dict(arm=arm, total=int(total), children=int(children), sha256=sha)
                rows.append(row)
            print(case, maps.summary(rows, "total", args[-1]*1000), flush=True)
            data["samples"][case] = rows
        assert data["binaries"] == {k: cycle.digest(temp / k) for k in TREES}
    assert contracts.pin_cli() == meta["revisions"]
    save(path, data)


def projects(path, meta):
    data = dict(**meta, project=staking_setup.verify(), libs={}, binaries={}, samples={})
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        temp = Path(tmp)
        for arm, tree in TREES.items():
            output = temp / (arm + "-time")
            data["libs"][arm] = link(tree, output)
            data["binaries"][arm] = cycle.digest(output)
        for case in ("app", "stake"):
            rows = []
            for arm in "ABBA"*5:
                load = os.getloadavg()[0]
                row = contracts.execute(temp, arm, case)
                print(case, arm, row["us"], row["wall"], load, flush=True)
                rows.append(dict(**row, load=load))
            data["samples"][case] = rows
        assert data["binaries"] == {k: cycle.digest(temp / (k+"-time")) for k in TREES}
    assert data["project"] == staking_setup.verify() and contracts.pin_cli() == meta["revisions"]
    save(path, data)


def run(folder):
    if sys.platform != "darwin":
        raise ValueError("Use Darwin RSS units")
    folder.mkdir(parents=True, exist_ok=True)
    meta = dict(machine=cycle.host(), revisions=contracts.pin_cli(), scripts=sources())
    assert [meta["revisions"][k]["commit"] for k in "AB"] == [BASE, FINAL]
    for name, measure in (("parser", parser), ("projects", projects)):
        path = folder / (name + ".json")
        if not path.exists():
            measure(path, meta)
    if not (folder / "volume.json").exists():
        volume.run(folder / "volume.json")
    if not (folder / "diagnostics.json").exists():
        diagnostics.measure(folder / "diagnostics.json", meta, NAMES)
    if not (folder / "app.json").exists():
        with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
            rows = [dict(arm=k, **cli.application(TREES[k], Path(tmp) / "stdout"))
                    for k in "ABBA"]
        save(folder / "app.json", dict(**meta, samples=rows))
    if not (folder / "core.json").exists():
        subprocess.run([sys.executable, HERE.parents[1] / "flow/core.py", folder / "core.json",
                        "--baseline", NAMES["A"], "--candidate", NAMES["B"]], check=True)
    if not (folder / "edits").exists():
        edits.measure(folder / "edits")
    assert contracts.pin_cli() == meta["revisions"]


def verify(folder):
    proof = subprocess.check_output(["lean", "-j1", "-M1000", "-DwarningAsError=true",
                                     HERE / "Counts.lean"], text=True)
    assert "sorryAx" not in proof
    for name in ("previous","update","after_prefix","chronological","bounded"):
        assert "Siblings.Counts." + name in proof
    meta = read(folder / "parser.json")
    assert meta["scripts"] == sources()
    assert [meta["revisions"][k]["commit"] for k in "AB"] == [BASE, FINAL]
    assert meta["revisions"]["A"]["cargo_lock"] == meta["revisions"]["B"]["cargo_lock"]
    assert meta["cases"] == CASES and set(meta["samples"]) == set(CASES)
    assert meta["libs"]["A"]["cairo_lang_syntax"] != meta["libs"]["B"]["cairo_lang_syntax"]
    for name, args in CASES.items():
        rows = meta["samples"][name]
        assert "".join(row["arm"] for row in rows) == "ABBA"*5
        assert len({r["sha256"] for r in rows}) == 1
        assert all(0 < r["children"] <= r["total"] for r in rows)
        print("|", name, "|", " | ".join(maps.summary(rows, k, args[-1]*1000)
                                         for k in ("children", "total")), "|")

    data = read(folder / "projects.json")
    app = read(folder / "app.json")
    for key in ("machine","scripts","revisions"):
        assert data[key] == app[key] == meta[key]
    assert data["project"] == read(HERE.parent / "contracts/profile.json")["project"]
    for k in "AB":
        assert all(meta["libs"][k][p] == h for p, h in data["libs"][k].items())
    for case in ("app", "stake"):
        rows = data["samples"][case]
        assert "".join(row["arm"] for row in rows) == "ABBA"*5
        assert all(0 < r["compiler"] <= r["wall"]*1000 and min(r["us"],r["rss_bytes"]) > 0
                   for r in rows)
        keys = ("sierra", "canonical", "functions", "statements")
        assert len({tuple(r[k] for k in keys) for r in rows}) == 1
        print("|", case, "|", " | ".join(maps.summary(rows,k,d) for k,d in
            (("compiler",10**6),("us",1000),("rss_bytes",2**20),("wall",1000))), "|")
    volume.verify(folder / "volume.json")
    diagnostics.check(folder / "diagnostics.json", meta)
    rows = app["samples"]
    assert "".join(r["arm"] for r in rows) == "ABBA"
    assert all(r["size"] == 87 and r["sha256"] == rows[0]["sha256"] for r in rows)
    control = read(folder / "core.json")
    assert not core.review(control)
    for arm in "AB":
        assert all(meta["revisions"][arm][k] == v for k,v in control["revisions"][arm].items())
    edits.review(folder / "edits", meta)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    args = argparse.ArgumentParser()
    args.add_argument("--run", type=Path)
    options = args.parse_args()
    configure()
    if options.run:
        run(options.run)
    verify(options.run or HERE)
