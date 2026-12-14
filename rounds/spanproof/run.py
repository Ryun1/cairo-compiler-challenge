"""Exact release counters for typed subspans, nested calldata and generated dispatch."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "linearmul"))
import deployed
from measure import ENV, WORK, diff, digest, host, parse, revision

TREES = dict(A=WORK / "elisionrun/persistent", B=WORK / "elisionrun/spanproof")
PINS = dict(A="dac5d1457af84d96ea6ade000213fd821147144d", B="702024c5849cb95741915d1a7fbb9bccea080516")
ORDER = "AAAAABBAABBA"
CONFIG = '[crate_roots]\npreview = "."\n[config.global]\nedition = "2024_07"\n'


def project():
    prefix, separator, _ = (HERE / "packet.cairo").read_text().partition("fn run(")
    assert separator
    return prefix + (HERE / "../arrayproof/preview.cairo").read_text()


def grid():
    cases = []
    edges = [*range(7), 2**32 - 1]
    for ty, start, size in product(("u32", "u256"), edges, edges):
        values = [8, 9, 1, 0, 15]
        if ty == "u256":
            values = [x + ((i + 1) << 128) for i, x in enumerate(values)]
        valid = start + size <= len(values)
        fields = ", ".join(f"v{i}: {ty}" for i in range(len(values)))
        args = ", ".join(map(str, values))
        elems = ", ".join(f"v{i}" for i in range(len(values)))
        fn = f"{ty}_{start}_{size}"
        code = f"let xs = array![{elems}].span().slice({start}, {size});"
        code += f" assert!(xs.len() == {size});"
        if valid and size > 0:
            code += f" assert!(*xs.at(0) == {values[start]});"
            code += f" assert!(*xs.at({size-1}) == {values[start + size - 1]});"
        panic = "" if valid else "#[should_panic(expected: ('Index out of bounds',))]"
        cases.append(f"""
#[inline(never)]
fn window_{fn}({fields}) {{ {code} }}
#[test]
{panic}
fn {"ok" if valid else "bad"}_{fn}() {{ window_{fn}({args}); }}
""")
    return "".join(cases)


def pins():
    return {k: dict(**revision(tree), binary=digest(tree / "target/release/cairo-test"))
            for k, tree in TREES.items()}


def sources():
    names = ("packet.cairo", "ledger.cairo", "guards.cairo", "../arrayproof/preview.cairo", "run.py",
             "../linearmul/deployed.py", "../flow/classes.rs", "../flow/measure.py")
    return {name: digest(HERE / name) for name in names} | {
        key: sha256(code.encode()).hexdigest() for key, code in (
            ("grid", grid()), ("project", project()), ("manifest", CONFIG))}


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

    test(128, "-s", folder / "grid.cairo")
    test(7, "-s", HERE / "ledger.cairo")
    test(11, "-s", HERE / "guards.cairo")
    test(7, "--starknet", "-s", HERE / "packet.cairo")
    test(6, "--starknet", folder / "preview")
    contract = json.loads(run(driver, "preview", folder / "preview"))
    return dict(vm=vm, contract=contract)


def review(data):
    assert __debug__ and data["sources"] == sources()
    assert {k: r["commit"] for k, r in data["revisions"].items()} == PINS
    assert data["order"] == ORDER
    assert data["hashes"] == [checksum(data["samples"][k]) for k in ORDER]
    assert set(data["samples"]) == set(PINS)
    a, b = [data["samples"][k] for k in "AB"]
    assert len(a["vm"]) == 159
    calls = dict(empty=1, one=2, batch=2, large=2, denied=1, external=4)
    for sample in (a, b):
        assert sample["contract"]["unsupported"] is None
        for suffix, count in calls.items():
            assert sample["vm"][f"preview::tests::{suffix}"]["syscall.LibraryCall"] == count
    def selectors(row):
        return {k: [e["selector"] for e in v] for k, v in row["contract"]["entries"].items()}
    assert selectors(a) == selectors(b) and len(selectors(a)["EXTERNAL"]) == 2
    assert a["contract"]["abi"] and a["contract"]["abi"] == b["contract"]["abi"]
    changes = list(diff(a["vm"], b["vm"]))
    for name, key, x, y in changes:
        if y > x:
            print("Increase", name, key, x, y)
    for k in ("steps", "gas", "holes", "builtin.range_check_builtin"):
        delta = [y - x for n, key, x, y in changes if key == k]
        print(k, "lower", sum(x < 0 for x in delta), "higher", sum(x > 0 for x in delta))
    for name in sorted(a["vm"]):
        if not name.startswith("grid::"):
            print(name, a["vm"][name], b["vm"][name])
    for k in ("sierra", "bytecode"):
        print(k, a["contract"][k], b["contract"][k])
    return changes


def main(output):
    assert __debug__ and not output.exists()
    revisions = pins()
    assert {k: x["commit"] for k, x in revisions.items()} == PINS
    data = dict(machine=host(), revisions=revisions, sources=sources(), order=ORDER,
                samples={}, hashes=[], drivers={}, libraries={})
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        (folder / "grid.cairo").write_text(grid())
        (folder / "preview").mkdir()
        (folder / "preview/cairo_project.toml").write_text(CONFIG)
        (folder / "preview/lib.cairo").write_text(project())
        for k, tree in TREES.items():
            data["libraries"][k] = deployed.link(tree, folder / k)
            data["drivers"][k] = digest(folder / k)
        for i, k in enumerate(ORDER):
            row = execute(TREES[k], folder / k, folder)
            assert data["samples"].setdefault(k, row) == row
            data["hashes"].append(checksum(row))
            print(i, k, data["hashes"][-1], flush=True)
    assert pins() == revisions
    review(data)
    with output.open("x") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
