"""Class comparison on the same pinned fixtures as rounds/flow."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from bench import WORK, ENV, host, digest, revision
import classes


def compile_all(root, tree, tool):
    result = {}
    for case in classes.CASES:
        raw = subprocess.check_output([tool,case,root/case],cwd=tree,env=ENV,timeout=300)
        row = json.loads(raw)
        row["selectors"] = {key:[e["selector"] for e in items]
                            for key,items in row.pop("entries").items()}
        row["abi"] = hashlib.sha256(json.dumps(row["abi"],sort_keys=True).encode()).hexdigest()
        result[case] = row
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="proof")
    p.add_argument("--candidate",default="global")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    drivers = {a:WORK/(t.name+"-classes") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(drivers[a])) for a,t in trees.items()}
    data = dict(machine=host(),jezero=classes.PIN,local=classes.local(),revisions=pins(),samples=[],
                runner=digest(Path(__file__)))
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        data["inputs"] = classes.prepare(WORK.parents[1]/"starknet-zig",root)
        for arm in "ABBA":
            result = compile_all(root,trees[arm],drivers[arm])
            data["samples"].append(dict(arm=arm,classes=result))
    if pins() != data["revisions"]:
        raise ValueError("Compiler changed")
    classes.review(data)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
