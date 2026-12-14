"""Exact release counters for dynamic split, scalar extent and generated dispatch."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import grid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "linearmul"))
import deployed
from measure import ENV, WORK, diff, digest, host, parse, revision

ROOT = WORK / "elisionrun"
ORDER = "AAAAABBAABBA"
CONFIG = '[crate_roots]\ngateway = "."\n[config.global]\nedition = "2024_07"\n'


def project():
    prefix, sep, _ = (HERE / "router.cairo").read_text().partition("fn check(")
    assert sep
    return prefix + (HERE / "dispatcher.cairo").read_text()


def pins(trees):
    return {k: dict(**revision(tree), binary=digest(tree / "target/release/cairo-test"))
            for k, tree in trees.items()}


def sources():
    names = ("router.cairo", "dispatcher.cairo", "chunks.cairo", "guards.cairo", "run.py", "grid.py",
             "../linearmul/deployed.py", "../flow/classes.rs", "../flow/measure.py")
    generated = [("project", project()), ("manifest", CONFIG)]
    generated.extend((k, getattr(grid, k)()) for k in ("pieces", "solo", "packets"))
    return {name: digest(HERE / name) for name in names} | {
        key: sha256(code.encode()).hexdigest() for key, code in generated}


def checksum(row):
    return sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()


def execute(tree, driver, folder):
    def run(*args):
        return subprocess.check_output(args, cwd=tree, env=ENV, timeout=180, text=True)

    vm = {}
    def test(count, *args):
        sample = parse(run(tree / "target/release/cairo-test", "--print-resource-usage", *args), count)
        assert not vm.keys() & sample.keys()
        vm.update(sample)

    for name, n in (("pieces", 75), ("packets", 52), ("solo", 13)):
        test(n, "-s", folder / f"{name}.cairo")
    test(10, "-s", HERE / "router.cairo")
    test(7, "--starknet", folder / "gateway")
    contract = json.loads(run(driver, "gateway", folder / "gateway"))
    return dict(vm=vm, contract=contract)


def review(data, expected=None):
    assert __debug__ and data["sources"] == sources()
    if expected is not None:
        assert [data["revisions"][k]["commit"] for k in "AB"] == expected
    assert data["order"] == ORDER
    assert data["hashes"] == [checksum(data["samples"][k]) for k in ORDER]
    assert set(data["samples"]) == set("AB")
    a, b = [data["samples"][k] for k in "AB"]
    assert len(a["vm"]) == 157
    calls = dict(empty=1, one=1, batch=1, batch_exact=1, alerts=6, batch_meter=1, batch_tags=1)
    for sample in (a, b):
        assert sample["contract"]["unsupported"] is None
        for suffix, count in calls.items():
            assert sample["vm"][f"gateway::tests::{suffix}"]["syscall.LibraryCall"] == count
    def selectors(row):
        return {k: [e["selector"] for e in v] for k, v in row["contract"]["entries"].items()}
    assert selectors(a) == selectors(b) and len(selectors(a)["EXTERNAL"]) == 3
    assert a["contract"]["abi"] and a["contract"]["abi"] == b["contract"]["abi"]
    changes = list(diff(a["vm"], b["vm"]))
    for name, key, x, y in changes:
        if y > x:
            print("Increase", name, key, x, y)
    for k in ("steps", "gas", "holes", "builtin.range_check_builtin"):
        delta = [y - x for n, key, x, y in changes if key == k]
        print(k, "lower", sum(x < 0 for x in delta), "higher", sum(x > 0 for x in delta))
    for name in sorted(a["vm"]):
        if name.startswith(("gateway::", "router::")):
            print(name, a["vm"][name], b["vm"][name])
    for k in ("sierra", "bytecode"):
        print(k, a["contract"][k], b["contract"][k])
    return changes


def main(before, after, output):
    trees = dict(A=ROOT / before, B=ROOT / after)
    assert __debug__ and not output.exists()
    revisions = pins(trees)
    data = dict(machine=host(), revisions=revisions, sources=sources(), order=ORDER,
                samples={}, hashes=[], drivers={}, libraries={})
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        for k in ("pieces", "packets", "solo"):
            (folder / f"{k}.cairo").write_text(getattr(grid, k)())
        (folder / "gateway").mkdir()
        (folder / "gateway/cairo_project.toml").write_text(CONFIG)
        (folder / "gateway/lib.cairo").write_text(project())
        for k, tree in trees.items():
            data["libraries"][k] = deployed.link(tree, folder / k)
            data["drivers"][k] = digest(folder / k)
        for i, k in enumerate(ORDER):
            row = execute(trees[k], folder / k, folder)
            assert data["samples"].setdefault(k, row) == row
            data["hashes"].append(checksum(row))
            print(i, k, data["hashes"][-1], flush=True)
    assert pins(trees) == revisions
    review(data)
    with output.open("x") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
