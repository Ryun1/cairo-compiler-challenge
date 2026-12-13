"""Compile only the original Starknet ERC20 source, without test setup."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from bench import ENV, ERC20, HERE, PROJECT, WORK, digest, host, revision
import link

TMP = WORK / "elisionrun"
CONFIG = PROJECT + "/cairo_project.toml"


def compile_classes():
    trees = {"A": TMP / "products", "B": TMP / "balances"}
    drivers = {arm: TMP / f"{tree.name}-classes" for arm,tree in trees.items()}
    for arm,tree in trees.items():
        link.link(tree,drivers[arm],"classes.rs")
    def pins():
        return {arm:dict(**revision(t),binary=digest(drivers[arm])) for arm,t in trees.items()}
    data = dict(machine=host(), revisions=pins(), samples=[])
    with tempfile.TemporaryDirectory(dir=TMP) as folder:
        path = Path(folder)
        for name,src in (("lib.cairo",ERC20), ("cairo_project.toml",CONFIG)):
            dest = path/name
            dest.write_bytes((trees["A"]/src).read_bytes())
            assert dest.read_bytes() == (trees["B"]/src).read_bytes()
            data[src] = digest(dest)
        for arm in "ABBA":
            cmd = [drivers[arm],"erc20",path]
            row = json.loads(subprocess.check_output(cmd,cwd=trees[arm],env=ENV,timeout=120))
            data["samples"].append(dict(arm=arm,**row))
    assert pins() == data["revisions"]
    return data


def check(data):
    a,b,c,d = data["samples"]
    assert a==d and b==c and a["arm"]=="A" and b["arm"]=="B"
    assert a["abi"] and a["abi"]==b["abi"]
    assert a["unsupported"] is None and b["unsupported"] is None
    assert a["compiled_hash"] != b["compiled_hash"]
    def selectors(s):
        return {k:[row["selector"] for row in v] for k,v in s["entries"].items()}
    assert selectors(a)==selectors(b)
    print("External entry points",len(selectors(a)["EXTERNAL"]))
    print("Sierra words",a["sierra"],b["sierra"],"CASM words",a["bytecode"],b["bytecode"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--write",type=Path)
    args = parser.parse_args()
    result = compile_classes()
    check(result)
    if args.write:
        with args.write.open("x") as out:
            json.dump(result,out,sort_keys=True,indent=2)
            out.write("\n")
    else:
        old = json.loads((HERE/"erc20.json").read_text())
        for k in ("samples",ERC20,CONFIG):
            assert result[k] == old[k]
        for arm in "AB":
            assert result["revisions"][arm]["tree"]==old["revisions"][arm]["tree"]
