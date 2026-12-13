"""Use the original class fixtures with the perf/budget baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from run import WORK, ENV, host, digest, revision
import classes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--candidate", default="proof")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new path")
    trees = {"A":WORK/"refine","B":WORK/args.candidate}
    drivers = {k:WORK/(v.name+"-classes") for k,v in trees.items()}
    def pins():
        return {k:dict(**revision(t),driver=digest(drivers[k])) for k,t in trees.items()}
    data = dict(machine=host(),jezero=classes.PIN,local=classes.local(),revisions=pins(),samples=[],
                runner=digest(Path(__file__)))
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        data["inputs"] = classes.prepare(WORK.parents[1]/"starknet-zig",root)
        for arm in "ABBA":
            results = {}
            for case in classes.CASES:
                out = subprocess.check_output([drivers[arm],case,root/case],
                                              text=True,cwd=trees[arm],env=ENV,timeout=300)
                row = json.loads(out)
                row["selectors"] = {k:[e["selector"] for e in v] for k,v in row.pop("entries").items()}
                row["abi"] = hashlib.sha256(json.dumps(row["abi"],sort_keys=True).encode()).hexdigest()
                results[case] = row
            data["samples"].append(dict(arm=arm,classes=results))
    if pins() != data["revisions"]:
        raise ValueError("Compiler changed")
    classes.review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
