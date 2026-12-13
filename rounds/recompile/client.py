"""Measure exact release editor builds against a fresh compilation on every state."""
from pathlib import Path
import json
from statistics import median
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"regions/relationindex"))
import edits
from edits import cycle
PINS={"assembly":"58f09a382cfbcec9d5509559f2ec3d7192d3beda",
      "recompile":"b31a8b36acd3c0cd1de67ebcfe252d066ef4727c"}
ARMS=dict(zip("AB",PINS))
SEEDS=list(range(311,371,3))


def capture(folder):
    scratch=cycle.WORK/"recompilerun"
    cycle.FOLDER=scratch/"linked"
    cycle.FOLDER.mkdir(exist_ok=True)
    folder.mkdir(exist_ok=True)
    libs={}
    for arm,name in ARMS.items():
        out=cycle.FOLDER/name
        if not out.exists():
            libs[arm]=edits.link(cycle.WORK/name,out)
    meta=folder/"manifest.json"
    if not meta.exists():
        assert set(libs)==set(ARMS)
        data=dict(pins=cycle.pins(ARMS),cli={k:cycle.digest(cycle.WORK/n/"target/release/cairo-test") for k,n in ARMS.items()},
                  deps=libs,source=cycle.digest(Path(__file__)),machine=cycle.host(),
                  harness=cycle.digest(Path(cycle.__file__)),link=cycle.digest(Path(edits.__file__)))
        with meta.open("x") as fp:
            json.dump(data,fp,sort_keys=True,indent=2)
            fp.write("\n")
    assert cycle.pins(ARMS)==edits.read(meta)["pins"]
    cycle.run(folder,ARMS.copy(),"cycle",12,0,True)
    for n in SEEDS:
        cycle.run(folder,ARMS.copy(),"cycle",24,n)
    for n in SEEDS[:5]:
        cycle.run(folder,ARMS.copy(),"bulk",480,n)


def review(folder):
    meta=edits.read(folder/"manifest.json")
    proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Index.lean"],text=True)
    assert "sorryAx" not in proof and all("Managed."+k in proof for k in ("retain","reset","reads","select"))
    assert meta["source"]==cycle.digest(Path(__file__))
    assert meta["harness"]==cycle.digest(Path(cycle.__file__))
    assert meta["link"]==cycle.digest(Path(edits.__file__))
    assert set(meta["deps"]["A"])==set(meta["deps"]["B"])
    assert meta["pins"]["A"]["cargo_lock"]==meta["pins"]["B"]["cargo_lock"]
    assert all(meta["pins"][k]["commit"]==PINS[n] for k,n in ARMS.items())
    base=edits.read(HERE.parent/"assembly/link.json")
    assert meta["cli"]["A"]==base["compiler"]["binary"]
    for mode,seeds in (("cycle",[0]),("cycle",SEEDS),("bulk",SEEDS[:5])):
        runs=[]
        for n in seeds:
            data=edits.read(folder/f"{mode}{n}.json")
            cycle.validate(data)
            assert data["seed"]==n and data["mode"]==mode and data["machine"]==meta["machine"]
            assert data["order"]=="ABBA" and data["control"]==(n==0)
            assert data["steps"]==(12 if n==0 else 24 if mode=="cycle" else 480)
            assert data["pins"]=={k:meta["pins"][k if n else "A"] for k in "AB"}
            runs.append(data["samples"])
        def report(label,fn):
            values=[tuple(median(fn(row) for row,k in zip(samples,"ABBA") if k==a) for a in "AB") for samples in runs]
            print(mode,len(seeds),label,*(round(median(v),3) for v in zip(*values)),sum(x>y for x,y in values))
        report("RSS MB",lambda row:row["rss"]/1e6)
        report("warm ms",lambda row:median(r[2] for r in row["values"][1:])/1e6)
        report("submission ms",lambda row:median(r[0] for r in row["values"][1:])/1e6)
        if mode=="cycle":
            report("cold ms",lambda row:row["values"][0][2]/1e6)
            for label,steps in (("local",(1,9,11)),("dependency",(4,5,8)),("membership",(2,3,6,7,10))):
                report(label,lambda row:median(r[2] for j,r in enumerate(row["values"]) if j%12 in steps)/1e6)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    if len(sys.argv)>1:
        capture(Path(sys.argv[1]))
    review(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"results")
