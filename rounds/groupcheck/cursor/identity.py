"""Replay the exact parent lowering and metering receipt on the cursor revision."""

import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import linker
import receipt

CANDIDATES = {
    "initial": "a564b1231c59d6523057c95a3920a8665475917f",
    "final": "d04323296e7eb7bf4abdd87df436d45926ddef2b",
}


def replay(candidate):
    tree = linker.WORK / "cursor"
    release = tree / "target/release"
    expected = json.loads((HERE.parent / "programs.json").read_text())
    with (
        patch.multiple(linker, TREE=tree, RELEASE=release),
        patch.multiple(
            receipt,
            TREE=tree,
            RELEASE=release,
            COMMIT=candidate,
            TEMP=linker.WORK / "cursorrun",
        ),
    ):
        fresh = receipt.capture_all()
    for key in ("cases", "sources", "programs", "samples"):
        if fresh[key] != expected[key]:
            raise ValueError("different " + key)
    print("all three policies reproduce all ten reference artifacts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=CANDIDATES, nargs="?", default="final")
    replay(CANDIDATES[parser.parse_args().stage])
