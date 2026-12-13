"""Measure the output of the complete staking compilation when optimization changes code."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, revision
import staking_setup


def sources():
    return {n:digest(HERE/n) for n in ["runtime_staking.py","staking.rs","staking_setup.py"]}


def review(data):
    if data["sources"]!=sources() or data["project"]["pins"]!={k:list(v) for k,v in staking_setup.pins().items()}:
        raise ValueError("Wrong staking program")
    a,b,c,d = data["samples"]
    if a!=d or b!=c or a["arm"]!="A" or b["arm"]!="B":
        raise ValueError("Inconsistent compiler output")
    control = json.loads((HERE/"staking.json").read_text())["samples"][0]
    if any(a[k]!=control[k] for k in ("functions","statements","original","canonical","casm","bytes")):
        raise ValueError("Staking baseline mismatch")
    for k in ("functions","statements","lines","bytes"):
        if min(a[k],b[k])<=0:
            raise ValueError("Missing program")
        print("staking",k,a[k],b[k],round((b[k]/a[k]-1)*100,3))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",required=True)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh file")
    trees = {"A":WORK/"previous","B":WORK/args.candidate}
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-staking")),
                       lower=digest(t/"target/release/sierra-compile"),
                       common=digest(t/"tests/benches/common/mod.rs")) for a,t in trees.items()}
    data = dict(machine=host(),project=staking_setup.verify(),sources=sources(),
                revisions=pins(),samples=[])
    for arm in "ABBA":
        tree = trees[arm]
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            out = Path(tmp)
            result = subprocess.run([WORK/(tree.name+"-staking"),staking_setup.ROOT,out],
                                    cwd=tree,env=ENV,check=True,stderr=subprocess.PIPE,timeout=180)
            funcs,stmts = map(int,re.search(rb"^result \d+ (\d+) (\d+)$",result.stderr,re.M).groups())
            casm = out/"out.casm"
            subprocess.run([tree/"target/release/sierra-compile",out/"original.sierra",casm],
                           cwd=tree,env=ENV,check=True,timeout=180)
            data["samples"].append(dict(arm=arm,functions=funcs,statements=stmts,
                original=digest(out/"original.sierra"),canonical=digest(out/"program.sierra"),
                casm=digest(casm),bytes=casm.stat().st_size,lines=len(casm.read_bytes().splitlines())))
            print(arm,funcs,stmts,flush=True)
    if pins()!=data["revisions"] or data["project"]!=staking_setup.verify():
        raise ValueError("Changed inputs")
    review(json.loads(json.dumps(data)))
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
