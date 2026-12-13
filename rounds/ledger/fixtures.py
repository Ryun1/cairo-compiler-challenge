"""Rebuild contract outputs at the individual parents and on the merged branch."""
from pathlib import Path
import json
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"integration"))
import artifacts as art
from measure import ENV, WORK, digest, revision

STAGES = ("selection", "elisionrun/balances", "elisionrun/tails", "u256regions", "ledger")


def capture(dest, output):
    data = dict(source=digest(art.HERE/"artifacts.rs"), stages={})
    names = re.findall(r'#\[test_case\("([^"]+)"\)\]',
                       (WORK/"ledger"/art.STARKNET/"src/compile_test.rs").read_text())
    if len(names) != 20:
        raise ValueError("Missing fixture")
    for stage in STAGES:
        tree = WORK/stage
        before = revision(tree)
        root = dest/stage
        root.mkdir(parents=True, exist_ok=True)
        driver = root/"driver"
        art.link(tree, driver, art.HERE/"artifacts.rs")
        runs = []
        for i in range(2):
            text = subprocess.check_output([driver,root,*names],cwd=tree,text=True,env=ENV)
            hashes = dict(line.split() for line in text.splitlines())
            rows = {}
            for name in names:
                stem = name.replace("::","__")
                row = art.compare(WORK/"selection"/art.FIXTURES,root,stem)
                rows[name] = dict(**row, hash=hashes[name])
            runs.append(rows)
        if runs[0]!=runs[1] or before!=revision(tree):
            raise ValueError("Unstable capture")
        data["stages"][stage] = dict(**before, binary=digest(driver), rows=runs[0])
        print(stage,[(n,r["words"],r["lost"],r["gained"]) for n,r in rows.items() if r["changed"]],flush=True)
    with output.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__=="__main__":
    capture(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
