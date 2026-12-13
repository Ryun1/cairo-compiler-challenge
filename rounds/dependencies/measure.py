"""Interleave the same whole-class search with broad and narrow dependencies."""
import argparse
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"targets"))
import driver
import run

WORK = run.WORK
PIN = "dbac1baf76208a1f0be083f61570b9215d7bce1a"


def build():
    # Use the frozen class driver unchanged in an isolated output directory.
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        driver.TREE,driver.WORK = WORK/"policy",Path(tmp)
        try:
            driver.build()
            shutil.copy2(Path(tmp)/"targets-classes",WORK/"policy-classes")
        finally:
            driver.TREE,driver.WORK = run.TREE,WORK


def inputs():
    paths = ["measure.py","../targets/driver.py","../targets/run.py","../targets/one.json"]
    return {p:run.digest(HERE/p) for p in paths}


def check(data):
    baseline = json.loads((HERE.parent/"targets/one.json").read_text())
    target = baseline["samples"][1]
    if data["machine"]!=baseline["machine"] or data["sources"]!=inputs():
        raise ValueError("Changed experiment")
    if data["revisions"]["A"]!=baseline["revision"] or data["inputs"]!=baseline["inputs"]:
        raise ValueError("Changed reference")
    if data["fixtures"]!=baseline["fixtures"] or len(data["samples"])!=4:
        raise ValueError("Changed cases")
    for arm,row in zip("ABBA",data["samples"]):
        if row["arm"]!=arm or row["classes"]!=target["classes"] or row["programs"]!=target["programs"]:
            raise ValueError("Candidate artifact differs")
        if set(row["ns"])!=set(target["ns"]) or min(row["ns"].values())<=0:
            raise ValueError("Invalid timing")
    return [r["ns"] for r in data["samples"]]


def measure(output,control):
    if output.exists():
        raise ValueError("Choose a fresh path")
    trees = dict(A=run.TREE,B=run.TREE if control else WORK/"policy")
    tools = {k:WORK/(t.name+"-classes") for k,t in trees.items()}
    def pins():
        return {k:dict(**run.revision(t),driver=run.digest(tools[k]),
                       cli=run.digest(t/"target/release/starknet-compile")) for k,t in trees.items()}
    data = dict(machine=run.host(),revisions=pins(),sources=inputs(),samples=[],
                fixtures=run.canonical(run.sizes.sources()))
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        data["inputs"] = run.classes.prepare(WORK.parents[1]/"starknet-zig",root)
        for name,code in run.sizes.sources().items():
            (root/name).mkdir()
            (root/name/"cairo_project.toml").write_text('[crate_roots]\nwidths = "."\n[config.global]\nedition = "2024_07"\n')
            (root/name/"lib.cairo").write_text(code)
        for arm in "ABBA":
            row = dict(arm=arm,ns={},classes={},programs={})
            for name in [*run.classes.CASES,*run.sizes.sources()]:
                cmd = [tools[arm],name,root/name,"compact"]
                result = json.loads(subprocess.check_output(cmd,cwd=trees[arm],env=run.ENV,timeout=150))
                row["ns"][name] = result.pop("ns")
                row["programs"][name] = run.canonical(result.pop("program"))
                row["classes"][name] = run.normalize(result)
            data["samples"].append(row)
            print(arm,round(sum(row["ns"].values())/1e6,1),flush=True)
    if data["revisions"]!=pins():
        raise ValueError("Compiler changed")
    with output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")
    check(data)


def review():
    recorded = [json.loads((HERE/(name+".json")).read_text()) for name in ("control","one","two")]
    if recorded[0]["revisions"]["A"]!=recorded[0]["revisions"]["B"]:
        raise ValueError("Invalid control")
    if recorded[1]["revisions"]!=recorded[2]["revisions"] or recorded[1]["revisions"]["B"]["commit"]!=PIN:
        raise ValueError("Invalid candidate")
    control,one,two = [check(d) for d in recorded]
    for key in ["total",*control[0]]:
        def ns(r):
            return sum(r.values()) if key=="total" else r[key]
        aa = [ns(r) for r in control]
        noise = max(0.03,max(aa)/min(aa)-1)
        pairs = [(ns(s[a]),ns(s[b])) for s in [one,two] for a,b in [(0,1),(3,2)]]
        a,b = [statistics.median(group) for group in zip(*pairs)]
        print(key,round(a/1e6,2),round(b/1e6,2),round(100*(b/a-1),1),
              "noise",round(100*noise,1),"clear",all(y/x<1-noise for x,y in pairs))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=["build","control","one","two","review"])
    action = parser.parse_args().action
    if action=="build":
        build()
    elif action=="review":
        review()
    else:
        measure(HERE/(action+".json"),action=="control")
