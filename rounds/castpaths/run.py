"""Release-only A/A and paired A/B/B/A repeats. Hash repeated identical payloads."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import corpus

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "linearmul"))
import deployed
from measure import ENV, WORK, diff, digest, host, parse, revision

TREES = dict(A=WORK / "certified", B=WORK / "elisionrun/castpaths")
PINS = dict(A="af2058f56c179ff71c60c061ea736c0134499f9f", B="3dd0ecd12dd613045186f35d45422b6ce1439d0e")
PROJECT = HERE / "migration"
ORDER = "AAAAABBAABBA"


def pins():
    return {k: dict(**revision(tree), binary=digest(tree / "target/release/cairo-test"))
            for k, tree in TREES.items()}


def sources():
    names = ("adapter.cairo", "negative.cairo", "migration/cairo_project.toml", "migration/lib.cairo",
             "run.py", "corpus.py", "../linearmul/deployed.py", "../flow/classes.rs", "../flow/measure.py")
    files = {name: digest(HERE / name) for name in names}
    for tag in corpus.DOMAINS:
        files[tag] = hashlib.sha256(corpus.source(tag).encode()).hexdigest()
    return files


def checksum(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()


def execute(tree, driver, folder):
    def run(*args):
        return subprocess.check_output(args, cwd=tree, env=ENV, timeout=180, text=True)
    vm = {}
    def test(count, *args):
        sample = parse(run(tree / "target/release/cairo-test", "--print-resource-usage", *args), count)
        assert not vm.keys() & sample.keys()
        vm.update(sample)
    for tag in corpus.DOMAINS:
        code = folder / "grid.cairo"
        code.write_text(corpus.source(tag))
        test(36, "-s", code)
    test(7, "-s", HERE / "adapter.cairo")
    test(6, "-s", HERE / "negative.cairo")
    test(8, "--starknet", PROJECT)
    contract = json.loads(run(driver, "migration", PROJECT))
    return dict(vm=vm, contract=contract)


def review(data):
    assert __debug__ and data["sources"] == sources()
    assert {k: r["commit"] for k, r in data["revisions"].items()} == PINS
    assert data["order"] == ORDER
    assert data["hashes"] == [checksum(data["samples"][k]) for k in ORDER]
    assert set(data["samples"]) == set(PINS)
    a, b = [data["samples"][k] for k in "AB"]
    assert len(a["vm"]) == 453
    for sample in (a, b):
        assert sample["contract"]["unsupported"] is None
        for name, counts in sample["vm"].items():
            if name.startswith("migration::"):
                suffix = name.split("::")[-1]
                assert counts["syscall.StorageRead"] == counts["syscall.LibraryCall"] == (2 if suffix == "negative" else 3)
                assert counts["syscall.StorageWrite"] == (1 if suffix in ("negative", "amount", "discount", "premium") else 2)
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
    for name in a["vm"]:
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
