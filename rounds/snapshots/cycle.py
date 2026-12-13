"""Check fresh builds on every distinct project state and interleave sequential editor actions."""
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK, ENV, digest, host, revision
FOLDER=WORK/"snapshotrun"
MED=statistics.median
SEQUENCE=[0,1,1,1,2,3,3,3,4,5,5,0]


def pins(arms):
    return {k:dict(**revision(WORK/n),binary=digest(FOLDER/n)) for k,n in arms.items()}


def exercise(tree,mode,steps,seed):
    proc=subprocess.run(["/usr/bin/time","-l",FOLDER/tree,mode,str(steps),str(seed)],
                         cwd=WORK/tree,env=ENV,capture_output=True,text=True,timeout=1800)
    if proc.returncode:
        raise ValueError(proc.stderr[-1500:])
    rss=int(re.search(r"(\d+)\s+maximum resident set size",proc.stderr)[1])
    rows=[]
    for line in proc.stdout.splitlines():
        i,p,s,c,t,n,artifact=json.loads(line)
        assert (i,p)==(len(rows),i%12)
        assert bool(artifact)==(mode!="bulk")
        outputs=hashlib.sha256(json.dumps(artifact,sort_keys=True).encode()).hexdigest()
        rows.append([s,c,t,n,outputs])
    assert len(rows)==steps
    return dict(rss=rss,values=rows)


def validate(data):
    assert data["source"]==digest(HERE/"client.rs")
    mode=data["mode"]
    steps=data["steps"]
    seed=data["seed"]
    assert steps%12==0 and len(data["samples"])==4
    if mode=="cycle":
        assert len(data["fresh"]["values"])==steps
        reference=data["fresh"]["values"]
        for i in range(0,steps,12):
            classes=[r[4] for r in reference[i:i+12]]
            assert [list(dict.fromkeys(classes)).index(h) for h in classes]==SEQUENCE
            if i:
                assert reference[0][4]==classes[0] and reference[i-12+9][4]==classes[1]
    for row in data["samples"]:
        assert len(row["values"])==steps and row["rss"]>0
        for i,(s,c,t,n,h) in enumerate(row["values"]):
            assert 0<s<=t and n==(215 if mode=="cycle" else 2015)+(i%12 in (2,3,4,6,7,8,10))
            if mode=="cycle":
                assert s<=c<=t and reference[i][4]==h
            else:
                assert not c


def run(path,trees,mode,steps,seed,control=False):
    path.mkdir(parents=True,exist_ok=True)
    out=path/(mode+str(seed)+".json")
    if control:
        trees["B"]=trees["A"]
    data=dict(machine=host(),pins=pins(trees),source=digest(HERE/"client.rs"),mode=mode,
              steps=steps,seed=seed,samples=[],order="ABBA",control=control)
    if out.exists():
        prior=json.loads(out.read_text())
        validate(prior)
        assert all(prior[k]==v for k,v in data.items() if k!="samples")
        return
    if mode=="cycle":
        data["fresh"]=exercise(trees["A"],"fresh",steps,seed)
    for k in data["order"]:
        row=exercise(trees[k],mode,steps,seed)
        data["samples"].append(row)
        print(mode,seed,k,round(MED(r[2] for r in row["values"][1:])/1e6,3),row["rss"],flush=True)
    validate(data)
    assert pins(trees)==data["pins"]
    with out.open("x") as fp:
        json.dump(data,fp,sort_keys=True,separators=(",",":"))
        fp.write("\n")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    dest=Path(sys.argv[1])
    args=dict(A=sys.argv[2],B=sys.argv[3])
    run(dest,args.copy(),"bulk",240,0,True)
    for j in range(4):
        run(dest,args.copy(),"bulk",480,10*j+1)
    run(dest,args.copy(),"cycle",12,0,True)
    for j in range(int(sys.argv[4])):
        run(dest,args.copy(),"cycle",24,3*j+1)
