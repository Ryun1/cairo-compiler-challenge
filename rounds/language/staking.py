"""Fresh staking builds with independent A/A, ABBA, ABBA receipts."""
from pathlib import Path
import json
import re
from statistics import median
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK, ENV, digest, host, revision
import staking_setup


def sources():
    return {n:digest(HERE/n) for n in ("staking.py","../flow/staking_setup.py",
                                       "../flow/staking.rs","../flow/link.py","../incremental/check.py")}


def collect(output,baseline,candidate):
    trees = {"A":WORK/baseline,"B":WORK/candidate}
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-staking")),
                       lower=digest(t/"target/release/sierra-compile"),
                       common=digest(t/"tests/benches/common/mod.rs")) for a,t in trees.items()}
    data = dict(machine=host(),project=staking_setup.verify(),sources=sources(),
                revisions=pins(),samples=[])
    for arm in "ABBA"*3:
        tree = trees[arm]
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            out = Path(tmp)
            result = subprocess.run([WORK/(tree.name+"-staking"),staking_setup.ROOT,out],
                                    cwd=tree,env=ENV,check=True,stderr=subprocess.PIPE,timeout=180)
            ns,funcs,stmts = map(int,re.search(rb"^result (\d+) (\d+) (\d+)$",result.stderr,re.M).groups())
            casm = out/"out.casm"
            subprocess.run([tree/"target/release/sierra-compile",out/"original.sierra",casm],
                           cwd=tree,env=ENV,check=True,timeout=180)
            data["samples"].append(dict(arm=arm,ns=ns,artifact=dict(functions=funcs,statements=stmts,
                original=digest(out/"original.sierra"),canonical=digest(out/"program.sierra"),
                casm=digest(casm),bytes=casm.stat().st_size,lines=len(casm.read_bytes().splitlines()))))
            print(output.name,arm,round(ns/1e6,2),stmts,flush=True)
    if pins()!=data["revisions"] or data["project"]!=staking_setup.verify():
        raise ValueError("Changed inputs")
    with output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


def review(series):
    control,one,two = series
    if control["revisions"]["A"]!=control["revisions"]["B"] or (
            control["revisions"]["A"]!=one["revisions"]["A"] or one["revisions"]!=two["revisions"]):
        raise ValueError("Different compiler inputs")
    artifacts = {}
    for trial in series:
        if (trial["sources"]!=sources() or trial["machine"]!=control["machine"] or
            trial["project"]!=control["project"] or
            trial["project"]["pins"]!={k:list(v) for k,v in staking_setup.pins().items()}):
            raise ValueError("Wrong staking program")
        rows = trial["samples"]
        if "".join(row["arm"] for row in rows)!="ABBA"*3:
            raise ValueError("Incomplete trial")
        for row in rows:
            tree = trial["revisions"][row["arm"]]["tree"]
            if row["ns"]<=0 or row["artifact"]!=artifacts.setdefault(tree,row["artifact"]):
                raise ValueError("Unstable program")
        times = [row["ns"]/1e6 for row in rows]
        pairs = [median(times[i::4]) for i in range(4)]
        print("staking (ms)",*[round(x,1) for x in pairs],"paired deltas (%)",
              *[round(100*(pairs[i]/pairs[j]-1),2) for i,j in [(1,0),(2,3)]])
    print("artifacts",artifacts)


if __name__=="__main__":
    root = Path(sys.argv[1])
    if len(sys.argv)==2:
        review([json.loads((root/("staking-"+name+".json")).read_text())
                for name in ("control","one","two")])
    else:
        a,b = sys.argv[2:]
        for name,candidate in (("control",a),("one",b),("two",b)):
            collect(root/("staking-"+name+".json"),a,candidate)
