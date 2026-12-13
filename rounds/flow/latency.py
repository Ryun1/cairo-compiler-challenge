"""Compare two release edit drivers on the same stable checkout."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from challenge import WORK, host
from judge import digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    binaries = {"A": args.before.resolve(), "B": args.after.resolve()}
    receipt = dict(machine=host(), executables={k: digest(v) for k, v in binaries.items()},
                   source=digest(HERE / "edit.rs"), samples=[])
    if args.output.exists():
        raise ValueError("Choose a fresh path")
    for mode in ("managed", "disk"):
        for arm in "ABBA":
            text = subprocess.check_output([binaries[arm], mode], cwd=WORK / ("candidate" if arm == "B" else "previous"),
                                           text=True, env=dict(os.environ, RAYON_NUM_THREADS="1"))
            times = {line.split()[0]: json.loads(line.split(" ", 1)[1]) for line in text.splitlines()}
            if set(times) != {"contracts/hello_starknet.cairo", "utils.cairo"} or any(
                    len(series) != 32 or min(series) <= 0 for series in times.values()):
                raise ValueError("Incomplete timing data")
            receipt["samples"].append(dict(mode=mode, arm=arm, edit_ns=times))
            print(mode, arm, {k: statistics.median(v) / 1e6 for k, v in times.items()}, flush=True)
    with args.output.open("x") as out:
        json.dump(receipt, out, indent=2, sort_keys=True)
        out.write("\n")


if __name__ == "__main__":
    main()
