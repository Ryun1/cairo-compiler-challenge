"""Direct edit-to-Sierra measurement with independent fresh builds for both revisions."""
import argparse
import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, revision
import link_staking
import staking_setup


def inputs():
    return {n:digest(HERE/n) for n in ["direct.py","staking_edit.rs","link_staking.py"]}


def link_control():
    # The previous release has no refresh method. Its only modes are A and fresh.
    source = (HERE/"staking_edit.rs").read_text()
    method = "group.refresh_file_overrides(&mut db, snapshot);"
    if source.count(method)!=1:
        raise ValueError("Unexpected driver")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)
        (path/"direct.rs").write_text(source.replace(method,'unreachable!();'))
        link_staking.HERE = path
        try:
            link_staking.link("previous","direct")
        finally:
            link_staking.HERE = HERE


def review(data):
    rows = data["samples"]
    if data["inputs"]!=inputs() or data["project"]["pins"]!={k:list(v) for k,v in staking_setup.pins().items()}:
        raise ValueError("Inputs changed")
    if "".join(r["arm"] for r in rows)!="ABBA"*8:
        raise ValueError("Wrong order")
    for arm in "AB":
        ref = data["fresh"][arm]
        if ref["arm"]!=arm or len(set(ref["outputs"]))!=13:
            raise ValueError("Missing variation")
        for r in [ref]+[r for r in rows if r["arm"]==arm]:
            if len(r["outputs"])!=13 or r["outputs"]!=ref["outputs"] or len(r["times"])!=13 or any(
                    count!=496 or not 0<submit<end for count,submit,end in r["times"]):
                raise ValueError("Stale or incomplete result")
    for index in [1,2]:
        values = [median(t[index] for t in r["times"][1:])/1e6 for r in rows]
        ratios = [(a+d)/(b+c) for a,b,c,d in zip(*(values[i::4] for i in range(4)))]
        print("submission" if index==1 else "wall",*(round(median(values[i::4]),2) for i in range(4)),
              "median ratio",round(median(ratios),3),"pairs",*[round(x,3) for x in ratios])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Choose new path")
    trees = {"A":WORK/"previous","B":WORK/"refine"}
    tools = {"A":WORK/"previous-direct","B":WORK/"refine-direct"}
    link_control()
    def pins():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),inputs=inputs(),project=staking_setup.verify(),
                fresh={},samples=[])
    def sample(arm,mode):
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            result = subprocess.check_output([tools[arm],staking_setup.ROOT,tmp,mode],
                text=True,cwd=trees[arm],env=ENV,timeout=600)
            times = [list(map(int,line.split())) for line in result.splitlines()]
            outputs = [digest(Path(tmp)/f"{i}.sierra") for i in range(13)]
            print(arm,mode,median(x[-1] for x in times[1:])/1e6,flush=True)
            return dict(arm=arm,times=times,outputs=outputs)
    for arm in "AB":
        data["fresh"][arm]=sample(arm,"fresh")
    for arm in "ABBA"*8:
        row = sample(arm,arm)
        if row["outputs"]!=data["fresh"][arm]["outputs"]:
            raise ValueError("Stale incremental program")
        data["samples"].append(row)
    if data["revisions"]!=pins() or data["project"]!=staking_setup.verify():
        raise ValueError("Changed inputs")
    review(json.loads(json.dumps(data)))
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
