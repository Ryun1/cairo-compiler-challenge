"""Sequential release compiler trials with per-child CPU, wall and peak RSS."""

from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from programs import HERE, inputs

sys.path.insert(0, str(HERE.parent / "flow"))
from measure import ENV, PROJECT, WORK, digest, host, parse, revision

TREES = {key: WORK / "elisionrun" / name for key, name in zip("ABDC", ("arrayproof", "arena", "suffixqueue", "persistent"))}
PINS = dict(A="9c2251d537405dc5cce7ae70f41121122879090a", B="53676af865de854c8d165888a0bdb07f6555e79c", D="68d5fa23ca08173145d3be808725b1394e557fad", C="dac5d1457af84d96ea6ade000213fd821147144d")
ORDER = "AAAA" + "ABDCCDBA" * 2
PROGRAMS = ("cairo-compile", "cairo-test", "starknet-compile", "sierra-compile")
ERC20 = "cairo_level_tests::contracts::erc20::erc_20"


def binary(tree, tool):
    return tree / "target/release" / tool


def pins():
    def pin(tree):
        def get(source):
            return subprocess.check_output(["git", "rev-parse", "HEAD:" + source],
                                           cwd=tree, text=True).strip()
        return dict(**revision(tree), programs={tool: digest(binary(tree, tool)) for tool in PROGRAMS},
                    inputs={name: get(name) for name in ("examples", PROJECT, "corelib")})
    return {k: pin(tree) for k, tree in TREES.items()}


def cases():
    fresh = inputs()
    codes = {name: sha256(body.encode()).hexdigest() for name, body in fresh.items()}
    return codes | {"examples": "examples", "erc20": ERC20}


def sources():
    return {name: digest(HERE / name) for name in ("run.py", "programs.py", "cycle.cairo",
                                                   "guards.cairo", "../arrayproof/codec.cairo")}


def command(tree, folder, name, path):
    if name == "erc20":
        return [binary(tree, "starknet-compile"), "-c", ERC20, PROJECT, path]
    args = ["examples"] if name == "examples" else ["-s", folder / f"{name}.cairo"]
    return [binary(tree, "cairo-compile"), *args, path]


def timed(tree, cmd):
    # wait4 observes this process only. macOS reports ru_maxrss in bytes.
    opts = dict(cwd=tree, env=ENV)
    load = os.getloadavg()[0]
    start = time.perf_counter_ns()
    with subprocess.Popen(cmd, **opts) as proc:
        child, status, usage = os.wait4(proc.pid, 0)
        stop = time.perf_counter_ns()
        proc.returncode = os.waitstatus_to_exitcode(status)
        assert child == proc.pid and proc.returncode == 0, cmd
    return dict(cpu=usage.ru_utime + usage.ru_stime, elapsed=(stop - start) / 1e9,
                peak_rss=usage.ru_maxrss, load=load)


def artifact(tree, folder, name, path):
    row = dict(output=digest(path), length=path.stat().st_size)
    if name == "erc20":
        contract = json.loads(path.read_text())
        assert contract["abi"] and len(contract["entry_points_by_type"]["EXTERNAL"]) > 0
        row.update(sierra=len(contract["sierra_program"]), external=len(contract["entry_points_by_type"]["EXTERNAL"]))
    else:
        linked = folder / "linked.casm"
        subprocess.run([binary(tree, "sierra-compile"), path, linked],
                       cwd=tree, env=ENV, timeout=300, check=True)
        row.update(casm=digest(linked), casm_length=linked.stat().st_size)
    return row


def controls(tree, folder):
    test = [binary(tree, "cairo-test"), "--print-resource-usage", "-s", HERE / "guards.cairo"]
    vm = parse(subprocess.check_output(test, cwd=tree, env=ENV, timeout=180, text=True), 4)
    bad = folder / "cycle.raw"
    err = subprocess.run([binary(tree, "cairo-compile"), "-s", HERE / "cycle.cairo", bad],
                         cwd=tree, env=ENV, timeout=180, capture_output=True, text=True)
    assert err.returncode == 1 and not bad.exists() and not err.stdout
    assert err.stderr.count("error[E3005]") == 1 and "Cannot inline" in err.stderr
    args = [binary(tree, "cairo-compile"), "-s", "--inlining-strategy", "avoid"]
    src = folder / "guards.cairo"
    raw = folder / "avoid.raw"
    subprocess.run([*args, src, raw], cwd=tree, env=ENV, timeout=180, check=True)
    avoided = artifact(tree, folder, "guards", raw)
    return dict(vm=vm, diagnostic=err.stderr.replace(str(HERE), "<round>"), avoid=avoided)


def execute(rebuild=False):
    initial = pins()
    assert {k: item["commit"] for k, item in initial.items()} == PINS
    results = dict(machine=host(), revisions=initial, sources=sources(), cases=cases(),
                   order=ORDER, samples={}, artifacts={}, controls={})
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        for name, code in inputs().items():
            (folder / f"{name}.cairo").write_text(code)
        for k, tree in TREES.items():
            results["controls"][k] = controls(tree, folder)
        for name in cases():
            path = folder / f"{name}.out"
            outputs = results["artifacts"][name] = {}
            # Warm up each compiler and verify that the emitted artifacts
            # are identical before collecting any resource samples.
            for k, tree in TREES.items():
                subprocess.run(command(tree, folder, name, path), cwd=tree, env=ENV,
                               timeout=300, check=True)
                outputs[k] = artifact(tree, folder, name, path)
                assert outputs[k] == outputs["A"], (name, k, outputs)
            if rebuild:
                continue
            rows = results["samples"][name] = []
            for k in ORDER:
                tree = TREES[k]
                path.unlink()
                row = timed(tree, command(tree, folder, name, path))
                row.update(arm=k, output=digest(path))
                assert row["output"] == outputs[k]["output"]
                rows.append(row)
                print(name, k, round(row["cpu"], 3), round(row["elapsed"], 3), row["peak_rss"], flush=True)
    assert pins() == initial
    return results


def show(data):
    assert data["machine"]["platform"].startswith("macOS-")
    assert data["order"] == ORDER and data["sources"] == sources() and data["cases"] == cases()
    assert {k: item["commit"] for k, item in data["revisions"].items()} == PINS
    assert all(pin["inputs"] == data["revisions"]["A"]["inputs"] for pin in data["revisions"].values())
    assert data["controls"]["A"] == data["controls"]["B"] == data["controls"]["D"] == data["controls"]["C"]
    assert set(data["samples"]) == set(data["artifacts"]) == set(cases())
    for name, rows in data["samples"].items():
        artifacts = data["artifacts"][name]
        assert artifacts["A"] == artifacts["B"] == artifacts["D"] == artifacts["C"]
        assert "".join(x["arm"] for x in rows) == ORDER
        assert all(row["output"] == artifacts["A"]["output"] for row in rows)
        for key in ("peak_rss", "cpu", "elapsed"):
            assert all(row[key] > 0 for row in rows)
            control = [row[key] for row in rows[:4]]
            a, b, d, c = [median(row[key] for row in rows[4:] if row["arm"] == arm) for arm in "ABDC"]
            def fmt(x):
                return f"{x / 2**20:.1f} MiB" if key == "peak_rss" else f"{x:.3f}s"
            print(name, key, "control", fmt(min(control)), fmt(max(control)), "paired",
                  fmt(a), fmt(b), fmt(d), fmt(c), f"{100 * (c/a - 1):+.1f}%")


if __name__ == "__main__":
    assert __debug__ and sys.platform == "darwin"
    dest = Path(sys.argv[1])
    assert not dest.exists()
    result = execute()
    show(result)
    with dest.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
