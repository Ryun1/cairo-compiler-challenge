"""Offline comparison of the Cairo repository's full staking scenario."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import tempfile

import staking_setup
from measure import ENV, HERE, WORK, digest, host, revision


def sources():
    return {k:digest(HERE/k) for k in ["staking.rs","staking.py","link_staking.py","staking_setup.py"]}


def review(data):
    rows = data["samples"]
    if data["sources"]!=sources() or data["cycles"]<2 or "".join(
            r["arm"] for r in rows)!="ABBA"*data["cycles"]:
        raise ValueError("Changed driver or missing samples")
    if data["project"]["pins"] != {k:list(v) for k,v in staking_setup.pins().items()}:
        raise ValueError("Different project")
    for key in ["canonical","casm","statements","functions"]:
        if len({r[key] for r in rows})!=1:
            raise ValueError(f"Different {key}")
    for arm in "AB":
        if len({r["original"] for r in rows if r["arm"]==arm})!=1:
            raise ValueError("Inconsistent emitted program")
    ns = [r["ns"] for r in rows]
    if min(ns)<=0 or rows[0]["statements"]!=84889 or rows[0]["functions"]!=534:
        raise ValueError("Unexpected input")
    ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(ns[j::4] for j in range(4)))]
    print("staking",*(round(median(ns[j::4])/1e6,1) for j in range(4)),
          round(median(ratios),3),sum(x>1 for x in ratios),"/",len(ratios))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--cycles",type=int,default=16)
    p.add_argument("--baseline",default="previous")
    p.add_argument("--candidate",default="names")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Choose new path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-staking")),
                       lower=digest(t/"target/release/sierra-compile"),
                       common=digest(t/"tests/benches/common/mod.rs")) for a,t in trees.items()}
    data = dict(machine=host(),project=staking_setup.verify(),cycles=args.cycles,sources=sources(),
                revisions=pins(),samples=[])
    for i,arm in enumerate("ABBA"*args.cycles):
        tree = trees[arm]
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            out = Path(tmp)
            result = subprocess.run([WORK/(tree.name+"-staking"),staking_setup.ROOT,out],
                                    cwd=tree,env=ENV,check=True,stderr=subprocess.PIPE,timeout=180)
            ns,funcs,stmts = map(int,re.search(rb"^result (\d+) (\d+) (\d+)$",result.stderr,re.M).groups())
            subprocess.run([tree/"target/release/sierra-compile",out/"original.sierra",out/"out.casm"],
                           cwd=tree,env=ENV,check=True,timeout=180)
            data["samples"].append(dict(arm=arm, ns=ns,functions=funcs,statements=stmts,
                original=digest(out/"original.sierra"),canonical=digest(out/"program.sierra"),
                casm=digest(out/"out.casm"),bytes=(out/"out.casm").stat().st_size))
            print(i,arm,ns/1e6,flush=True)
        if i%4==3 and (pins()!=data["revisions"] or data["project"]!=staking_setup.verify()):
            raise ValueError("Changed inputs")
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
    review(json.loads(args.output.read_text()))


if __name__=="__main__":
    main()
