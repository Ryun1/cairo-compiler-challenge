"""Cross-check concrete ordered joins, allocation reports, and release boundaries."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "terminal"))
import check as common

BASE = "7a04018142a544f7dd3d93b1f424b60361d8043f"
FINAL = "c840735f2b1d6b4fae4e3cc8208b0465ed76a32e"
TREES = {"A": "terminal", "B": "singletons"}


def verify(folder, retrace=False):
    output = subprocess.check_output(["lean", "-M1000", "-DwarningAsError=true",
                                     HERE / "Singletons.lean"], text=True)
    assert "sorryAx" not in output
    for name in ("diagonal", "unique", "existing", "singleton", "order", "lookup", "query"):
        assert f"Singletons.{name}" in output
    common.verify(folder, retrace, pair=(BASE, FINAL), names=TREES)
    if folder == HERE:
        prev = common.edits.read(HERE.parent / TREES["A"] / "release/manifest.json")
        meta = common.edits.read(HERE / "release/manifest.json")
        assert meta["revisions"]["A"] == prev["revisions"]["B"]


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, help="fresh receipt folder (Darwin)")
    parser.add_argument("--retrace", action="store_true")
    args = parser.parse_args()
    if args.run:
        common.run(args.run, pair=(BASE, FINAL), names=TREES)
    verify(args.run or HERE, args.retrace)


if __name__ == "__main__":
    main()
