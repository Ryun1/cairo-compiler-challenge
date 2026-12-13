"""Exact release counters for SDK-shaped calldata, local reads and generated dispatch."""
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

TREES = dict(A=WORK / "elisionrun/castpaths", B=WORK / "elisionrun/arrayproof")
PINS = dict(A="3dd0ecd12dd613045186f35d45422b6ce1439d0e", B="9c2251d537405dc5cce7ae70f41121122879090a")
ORDER = "AAAAABBAABBA"
CONFIG = '[crate_roots]\npreview = "."\n[config.global]\nedition = "2024_07"\n'


def project():
    prefix, separator, _ = (HERE / "relay.cairo").read_text().partition("fn run(")
    assert separator
    return prefix + (HERE / "preview.cairo").read_text()


def grid():
    cases = []
    values = [13, 2**32 - 1, 0, 3, 47, 17]
    for count in (0, 1, 3, 4, 6):
        for sequence in product("fb", repeat=4):
            tag = f"read_{count}_{''.join(sequence)}"
            args = ", ".join(f"v{i}: u32" for i in range(count))
            elems = ", ".join(f"v{i}" for i in range(count))
            data = values[:count]
            constants = ", ".join(map(str, data))
            expected, code = [], []
            for edge in sequence:
                method = "front" if edge == "f" else "back"
                code.append(f"*s.pop_{method}()?")
                if data:
                    expected.append(data.pop(0 if edge == "f" else -1))
            want = f"Some({tuple(expected)})" if len(expected) == 4 else "None"
            cases.append(f"""
#[inline(never)]
fn {tag}({args}) -> Option<(u32, u32, u32, u32)> {{
    let mut s: Span<u32> = array![{elems}].span();
    Some(({", ".join(code)}))
}}
#[test]
fn case_{tag}() {{
    assert!({tag}({constants}) == {want});
}}
""")
    return "".join(cases)


def pins():
    return {k: dict(**revision(tree), binary=digest(tree / "target/release/cairo-test"))
            for k, tree in TREES.items()}


def sources():
    names = ("relay.cairo", "codec.cairo", "guards.cairo", "preview.cairo", "run.py",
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

    test(80, "-s", folder / "grid.cairo")
    test(7, "-s", HERE / "codec.cairo")
    test(9, "-s", HERE / "guards.cairo")
    test(7, "--starknet", "-s", HERE / "relay.cairo")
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
    assert len(a["vm"]) == 109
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
