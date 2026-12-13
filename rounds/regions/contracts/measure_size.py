"""Whole-project compiler clocks and a separate dual lowering sidecar."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

from link import link
from profile_cost import APP, HERE, check_profile, cycle, staking_setup
from edits import read
sys.path.insert(0, str(HERE.parent / "relationindex"))
import review as maps

sys.path.insert(0, str(HERE.parent / "terminal"))
import diagnostics
from diagnostics import cli

sys.path.insert(0, str(HERE.parent / "edgeflow"))
import core

BASE = "c840735f2b1d6b4fae4e3cc8208b0465ed76a32e"
FINAL = "fcc7965b7163ce979ccc4dff19a75a5792c0f6f6"
NAMES = {"A": "singletons", "B": "exactsize"}
TREES = {a: cycle.WORK / n for a, n in NAMES.items()}
FILES = ("measure_size.py", "client.rs", "estimates.rs", "link.py", "overflow.rs")
CYCLES = 5


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


def build(folder):
    binaries, libs, overflow = {}, {}, {}
    for arm, tree in TREES.items():
        for meter in (False, True):
            path = folder / (arm + ("-meter" if meter else "-time"))
            pins = link(tree, path, meter=meter, compact=(arm == "B"))
            assert pins == libs.setdefault(arm, pins)
            binaries[path.name] = cycle.digest(path)
        path = folder / (arm + "-overflow")
        pins = link(tree,path,compact=(arm=="B"),driver=HERE/"overflow.rs")
        assert pins == libs[arm]
        binaries[path.name] = cycle.digest(path)
        overflow[arm] = subprocess.check_output([path],cwd=tree,env=cycle.ENV,text=True).splitlines()
    assert overflow["A"] == overflow["B"]
    return dict(binaries=binaries, libs=libs, overflow=overflow,
                sources={s: cycle.digest(HERE / s) for s in FILES})


def execute(temp, arm, case, meter=False):
    tree = TREES[arm]
    exe = temp / (arm + ("-meter" if meter else "-time"))
    project = APP if case == "app" else staking_setup.ROOT
    for name in ("original.sierra", "program.sierra"):
        (temp / name).unlink(missing_ok=True)
    out, err = (temp / n for n in ("stdout", "stderr"))
    start = time.perf_counter_ns()
    pid = os.fork()
    if not pid:
        try:
            os.chdir(tree)
            with out.open("wb") as stdout, err.open("wb") as stderr:
                os.dup2(stdout.fileno(), 1)
                os.dup2(stderr.fileno(), 2)
                os.execve(exe, [exe, case, project, temp], cycle.ENV)
        finally:
            os._exit(125)
    _, status, usage = os.wait4(pid, 0)
    wall = (time.perf_counter_ns() - start) // 1000
    if status:
        raise ValueError((arm, case, status, err.read_text()[-2000:]))
    result, ns, funcs, statements = err.read_text().split()
    assert result == "result"
    record = dict(arm=arm, functions=int(funcs), statements=int(statements),
                  sierra=cycle.digest(temp / "original.sierra"),
                  canonical=cycle.digest(temp / "program.sierra"))
    if meter:
        return record | inspect_calls(out)
    assert out.stat().st_size == 0
    return dict(**record, rss_bytes=usage.ru_maxrss, wall=wall, compiler=int(ns),
                us=round((usage.ru_utime + usage.ru_stime) * 10**6))


def inspect_calls(path):
    series = hashlib.sha256()
    assembly, backend = [0,0], [0,0]
    count = statements = dummies = code = overflows = 0
    for line in path.read_text().splitlines():
        tag, *parts = line.split()
        if tag == "overflow":
            overflows += 1
            series.update(line.encode() + b"\n")
            continue
        assert tag == "estimate"
        length, d, words, size, ac, ab, bc, bb = map(int, parts)
        assert size == words - d * 3 >= 0
        count += 1
        statements += length
        dummies += d
        code += size
        series.update((" ".join(parts[:4])+"\n").encode())
        for target, calls, requested in ((assembly, ac, ab), (backend, bc, bb)):
            target[0] += calls
            target[1] += requested
    assert count > 0
    return dict(calls=count, overflows=overflows, dummy_statements=statements, dummies=dummies,
                code_words=code, series=series.hexdigest(), assembly=assembly, backend=backend)


def pin_cli():
    return {k:dict(**cycle.revision(t), cli=cycle.digest(t / "target/release/cairo-compile"),
                   binary=cycle.digest(t / "target/release/cairo-test"))
            for k,t in TREES.items()}


def contracts(folder):
    path = folder / "projects.json"
    if path.exists():
        return
    if sys.platform != "darwin":
        raise ValueError("Use Darwin for peak RSS")
    project, revisions = staking_setup.verify(), pin_cli()
    assert list(r["commit"] for r in revisions.values()) == [BASE, FINAL]
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        temp = Path(tmp)
        tools = build(temp)
        data = dict(**tools, project=project, revisions=revisions, machine=cycle.host(),
                    samples={}, traffic={})
        for meter, kind, runs in ((True,"traffic",1),(False,"samples",CYCLES)):
            for case in ("app","stake"):
                rows = []
                for arm in "ABBA"*runs:
                    row = execute(temp, arm, case, meter)
                    print(kind, case, arm, row, flush=True)
                    rows.append(row)
                data[kind][case] = rows
        assert all(cycle.digest(temp / n) == h for n,h in data["binaries"].items())
    assert project == staking_setup.verify() and revisions == pin_cli()
    save(path,data)


def run(folder):
    folder.mkdir(parents=True,exist_ok=True)
    contracts(folder)
    cli.run(folder / "release", TREES)
    pins = cli.verify(folder / "release", (BASE,FINAL))
    if not (folder / "diagnostics.json").exists():
        diagnostics.measure(folder / "diagnostics.json", pins, NAMES)
    if not (folder / "core.json").exists():
        subprocess.run([sys.executable, HERE.parents[1] / "flow/core.py", folder / "core.json",
                        "--baseline", NAMES["A"], "--candidate", NAMES["B"]], check=True)


def reduction(rows, get):
    a,b = (median(get(row) for row in rows if row["arm"] == arm) for arm in "AB")
    return f"{a:,.0f} → {b:,.0f} ({100*(b/a-1):+.2f}%)"


def verify_projects(data):
    profile = check_profile()
    assert profile["project"] == data["project"]
    assert [data["revisions"][k]["commit"] for k in "AB"] == [BASE, FINAL]
    assert data["sources"] == {s: cycle.digest(HERE/s) for s in FILES}
    assert set(data["libs"]["A"]) == set(data["libs"]["B"])
    assert set(data["binaries"]) == {arm+suffix for arm in "AB" for suffix in ("-meter","-time","-overflow")}
    assert len(set(data["binaries"].values())) == 6
    left = data["overflow"]["A"]
    assert left == data["overflow"]["B"] and len(left) == 3
    assert left[:2] == ["32767 Ok(32768)", "32768 Ok(32769)"]
    assert left[2].startswith("32769 Err(") and "error: OffsetOverflow" in left[2]
    for case in ("app","stake"):
        rows, stats = data["samples"][case], data["traffic"][case]
        assert "".join(s["arm"] for s in rows) == "ABBA"*CYCLES
        assert "".join(s["arm"] for s in stats) == "ABBA"
        keys = ("functions","statements","sierra","canonical")
        assert len({tuple(r[k] for k in keys) for r in rows+stats}) == 1
        assert all(0 < r["compiler"] <= r["wall"]*1000 and min(r["us"],r["rss_bytes"])>0
                   for r in rows)
        keys = ("series","calls","overflows","dummy_statements","dummies","code_words")
        assert len({tuple(r[k] for k in keys) for r in stats}) == 1
        assert stats[0]["calls"] > 0 and stats[0]["overflows"] == 0
        if case == "stake":
            assert stats[0]["sierra"] == profile["stake_sierra"]
            assert stats[0]["canonical"] == profile["stake_canonical"]
        print(case, *(stats[0][k] for k in keys[1:]))
        print("|", case, "|", " | ".join(maps.summary(rows, k, d) for k,d in
            (("compiler",10**6),("us",1000),("rss_bytes",2**20),("wall",1000))), "|")
        for label,parts in (("assembly",["assembly"]),("backend",["backend"]),
                            ("combined",["assembly","backend"])):
            print("|",case,label,"|"," | ".join(
                reduction(stats,lambda r:sum(r[p][i] for p in parts)) for i in (0,1)),"|")


def verify(folder):
    proof = subprocess.check_output(["lean","-M1000","-DwarningAsError=true",HERE/"Sizing.lean"],
                                    text=True)
    assert "sorryAx" not in proof
    assert all("Sizing."+name in proof for name in ("words","immediate","prefixes","sparse","dummy"))
    data = read(folder / "projects.json")
    verify_projects(data)
    meta = cli.verify(folder / "release", (BASE,FINAL))
    assert data["machine"] == meta["machine"] and data["revisions"] == meta["revisions"]
    if folder == HERE:
        prev = read(HERE.parent / "singletons/release/manifest.json")
        assert meta["revisions"]["A"] == prev["revisions"]["B"]
    controls = read(folder / "core.json")
    assert not core.review(controls)
    for arm in NAMES:
        assert all(meta["revisions"][arm][k]==v for k,v in controls["revisions"][arm].items())
    assert controls["baseline"] == read(cli.HERE / "core.json")["baseline"]
    diagnostics.check(folder / "diagnostics.json", meta)
    for name in (*cli.sources(),"starknet"):
        rows = read(folder / "release" / (name+".json"))["samples"]
        print("|", name, "|", " | ".join(maps.summary(rows,k,d) for k,d in
              (("us",1000),("rss_bytes",2**20),("wall",1000))), "|")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run",type=Path,help="new Darwin receipts in fresh directory")
    args = parser.parse_args()
    if args.run:
        run(args.run)
    verify(args.run or HERE)
