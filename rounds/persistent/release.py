"""Re-run the unmodified wallet, serializer and adversarial array tests."""

from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from run import HERE, PINS, TREES, WORK, pins

spec = spec_from_file_location("wallet", HERE.parent / "arrayproof/run.py")
wallet = module_from_spec(spec)
spec.loader.exec_module(wallet)


def check(data):
    reference = json.loads((wallet.HERE / "results.json").read_text())
    assert data["sources"] == wallet.sources() == reference["sources"]
    assert data["sample"] == reference["samples"]["B"]
    assert data["hashes"] == [wallet.checksum(data["sample"])] * 4
    assert data["libraries"]["A"] == reference["libraries"]["B"]


def execute():
    initial = pins()
    assert {k: row["commit"] for k, row in initial.items()} == PINS
    report = dict(revisions=initial, sources=wallet.sources(), hashes=[], libraries={})
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        (folder / "grid.cairo").write_text(wallet.grid())
        (folder / "preview").mkdir()
        (folder / "preview/cairo_project.toml").write_text(wallet.CONFIG)
        (folder / "preview/lib.cairo").write_text(wallet.project())
        for k in "AC":
            report["libraries"][k] = wallet.deployed.link(TREES[k], folder / k)
        for k in "ACCA":
            row = wallet.execute(TREES[k], folder / k, folder)
            assert row == report.setdefault("sample", row)
            report["hashes"].append(wallet.checksum(row))
            print(k, len(row["vm"]), row["contract"]["compiled_hash"], flush=True)
    assert pins() == initial
    check(report)
    return report


if __name__ == "__main__":
    assert __debug__
    report = execute()
    with (HERE / "release.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
