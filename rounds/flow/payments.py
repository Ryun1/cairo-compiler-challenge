"""Compare all pinned Starknet tests and a deployed nonzero ERC20 workload."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from measure import HERE, WORK, ENV, PROJECT, digest, host, parse, revision, verify

SRC = "contracts/erc20.cairo"
CONFIG = "cairo_project.toml"


def proof():
    out = subprocess.check_output(["lean","-DwarningAsError=true", HERE/"Keys.lean"],text=True)
    if "sorryAx" in out:
        raise ValueError("Unproved rule")
    return out


def local():
    return {k:digest(HERE/k) for k in ["payments.py","payments.cairo","Keys.lean"]}


def review(data):
    if data["proof"]!=proof() or data["local"]!=local():
        raise ValueError("Changed model or tests")
    reference = json.loads((HERE/"applications.json").read_text())["samples"][0]["vm"]
    expected = {n for n in reference if n.startswith("cairo_level_tests::")}
    expected.update("cairo_level_tests::payments::"+n for n in
        ["transfer_and_read","transfer_self","transfer_and_fee","allowance","key_order_and_join"])
    if len(expected)!=92 or any(set(s["vm"])!=expected for s in data["samples"]):
        raise ValueError("Unexpected tests")
    changes = verify(data)
    changed = {name for name,_,_,_ in changes}
    worse = {name for name,_,x,y in changes if x<y}
    print(len(changed-worse),"strict gains",len(worse),"mixed or worse")
    for change in changes:
        print(*change)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="shared")
    p.add_argument("--candidate",default="keys")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    project = WORK/"base"/PROJECT
    upstream = {k:digest(project/k) for k in [SRC,CONFIG]}
    if any(digest(t/PROJECT/k)!=v for t in trees.values() for k,v in upstream.items()):
        raise ValueError("Upstream programs changed")
    initial = pins()
    samples = []
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)
        (path/CONFIG).write_bytes((project/CONFIG).read_bytes())
        (path/"lib.cairo").write_bytes((project/SRC).read_bytes()+(HERE/"payments.cairo").read_bytes())
        for arm in "ABBA":
            vm = {}
            for count,source in [(5,path),(87,PROJECT)]:
                out = subprocess.check_output([tools[arm],"--starknet","--print-resource-usage",source],
                                              cwd=trees[arm],env=ENV,text=True,timeout=300)
                vm.update(parse(out,count))
            samples.append(dict(arm=arm,vm=vm))
    if initial!=pins():
        raise ValueError("Compiler changed")
    data = dict(machine=host(),revisions=initial,upstream=upstream,local=local(),
                proof=proof(),samples=samples)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(data)


if __name__=="__main__":
    main()
