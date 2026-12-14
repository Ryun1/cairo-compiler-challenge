"""Compare identical API clients (A/B/C), plus an explicit managed reference (D)."""
from driver import cycle, src, SCRATCH, HERE
from pathlib import Path
from statistics import median
import hashlib
import json
import subprocess
import sys

BASE="base"
PRIOR="zenith"
NEXT="bulkrefresh"
PINS={BASE:"5972a12ede7ef3e197da187f10c5ff20ca47278b",
      PRIOR:"077c9d25b74e223da48ee043f0045641bb8dd9e6",NEXT:"08172dc4a184e92de95e86e9788624b9699d85bb"}
ARMS=dict(A=(BASE,"caller"),B=(PRIOR,"caller"),C=(NEXT,"caller"),D=(PRIOR,"managed"))
SEEDS=list(range(967,991,3))
RESULTS=HERE/"results"


def hashtext(s):
    return hashlib.sha256(s.encode()).hexdigest()


def meta(tree,kind):
    folder=SCRATCH/kind if kind=="errors" else SCRATCH/"aligned"/kind
    record=json.loads((folder/(tree+".json")).read_text())
    assert record["machine"]==cycle.host()
    assert record["revision"]==cycle.revision(cycle.WORK/tree)
    assert record["binary"]==cycle.digest(folder/tree)
    assert record["cli"]==cycle.digest(cycle.WORK/tree/"target/release/cairo-test")
    return record


def check(record,tree,kind):
    assert record["revision"]["commit"]==PINS[tree]
    assert record["source"]==hashtext(src(kind))
    assert len(record["libraries"])>=15


def save(name,data):
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS/(name+".json")).open("x") as f:
        json.dump(data,f,sort_keys=True,separators=(",",":"))
        f.write("\n")


def load(name):
    return json.loads((RESULTS/(name+".json")).read_text())


def diagnose(tree):
    binary=SCRATCH/"errors"/tree
    info=meta(tree,"errors")
    out={}
    for mode in ("reuse","fresh"):
        project=cycle.WORK/tree
        text=subprocess.check_output([binary,mode,"6"],cwd=project,env=cycle.ENV,text=True)
        rows=[]
        for line in text.splitlines():
            i,n,d,obj=json.loads(line)
            assert i==len(rows) and (obj or d.strip())
            rows.append([n,d.replace(str(project),"$TREE"),hashtext(json.dumps(obj,sort_keys=True)) if obj else None])
        assert len(rows)==120
        out[mode]=rows
        print(tree,mode,len(rows),flush=True)
    assert info==meta(tree,"errors")
    assert out["fresh"]==out["reuse"]
    save("errors-"+tree,dict(info=info,**out))


def order(seed):
    if seed==0:
        return "AAAA"
    s="ABCD"*2
    i=SEEDS.index(seed)%4
    x=s[i:i+4]
    return x+x[::-1]


def exercise(key,mode,seed):
    tree,kind=ARMS[key]
    cycle.FOLDER=SCRATCH/"aligned"/kind
    old=cycle.ENV
    cycle.ENV=dict(old,CARGO_MANIFEST_DIR=str(cycle.WORK/PRIOR/"tests"))
    try:
        return cycle.exercise(tree,mode,12,seed)
    finally:
        cycle.ENV=old


def verify_row(row):
    fresh=row["fresh"]
    assert row["order"]==order(row["seed"])
    assert set(fresh)==set(row["order"])
    for key in fresh:
        check(row["meta"][key],*ARMS[key])
        samples=[s for k,s in zip(row["order"],row["samples"],strict=True) if k==key]
        assert len(samples)==(2 if row["seed"] else 4)
        cycle.validate(dict(mode="cycle",steps=12,seed=row["seed"],source=cycle.digest(cycle.HERE/"client.rs"),
                       fresh=fresh[key],samples=samples if len(samples)==4 else samples*2))
    if row["seed"]:
        artifacts=lambda k:[v[4] for v in fresh[k]["values"]]
        assert artifacts("B")==artifacts("C")==artifacts("D")
        assert row["meta"]["B"]["libraries"]==row["meta"]["D"]["libraries"]


def capture(seed):
    arms=order(seed)
    keys=list(dict.fromkeys(arms))
    versions=lambda:{k:meta(*ARMS[k]) for k in keys}
    m=versions()
    fresh={k:exercise(k,"fresh",seed) for k in keys}
    row=dict(order=arms,seed=seed,fresh=fresh,meta=m,samples=[exercise(k,"cycle",seed) for k in arms])
    assert m==versions()
    verify_row(row)
    save("cycle"+str(seed),row)
    print("cycle",seed,flush=True)


def review():
    control=load("cycle0")
    rows=[load("cycle"+str(i)) for i in SEEDS]
    for seed,row in zip([0,*SEEDS],[control,*rows],strict=True):
        assert row["seed"]==seed
        assert set(row["meta"])==set(order(seed))
        verify_row(row)
        for k in row["meta"]:
            assert row["meta"][k]==rows[0]["meta"][k]
            assert row["meta"][k]["machine"]==control["meta"]["A"]["machine"]
    for k in "ABC":
        tree=ARMS[k][0]
        errors=load("errors-"+tree)
        check(errors["info"],tree,"errors")
        assert errors["info"]["machine"]==control["meta"]["A"]["machine"]
        assert errors["info"]["libraries"]==rows[0]["meta"][k]["libraries"]
        assert errors["reuse"]==errors["fresh"] and len(errors["fresh"])==120
        assert sum(h is None for n,d,h in errors["fresh"])==78
        # The fork ships one additional corelib source in the native scan.
        # Require exact diagnostics and all artifact hashes across releases.
        count_delta=int(tree!=BASE)
        assert errors["fresh"]==[[n+count_delta,d,h] for n,d,h in load("errors-base")["fresh"]]
    for label,metric in [
        ("warm",lambda s:median(v[2] for v in s["values"][1:])/1e6),
        ("submit",lambda s:median(v[0] for v in s["values"][1:])/1e6),
        ("first_edit",lambda s:s["values"][1][2]/1e6),
        ("body_and_import",lambda s:s["values"][4][2]/1e6),
        ("dependency_edit",lambda s:median(s["values"][i][2] for i in [5,8])/1e6),
        ("undo",lambda s:s["values"][11][2]/1e6),
        ("warm_total",lambda s:sum(v[2] for v in s["values"][1:])/1e6),
        ("session",lambda s:sum(v[2] for v in s["values"])/1e6),
        ("cold",lambda s:s["values"][0][2]/1e6),
        ("rss",lambda s:s["rss"]/2**20)]:
        ctrl=[metric(s) for s in control["samples"]]
        print("control",label,median(ctrl[::3]),median(ctrl[1:3]))
        pairs={k:[median(metric(s) for a,s in zip(r["order"],r["samples"]) if a==k)
                  for r in rows] for k in ARMS}
        print(label,{k:round(median(x),4) for k,x in pairs.items()})
        print("candidate wins", {k:sum(a>b for a,b in zip(pairs[k],pairs["C"])) for k in "ABD"})


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    if len(sys.argv)==1:
        review()
    elif sys.argv[1]=="errors":
        for tree in sys.argv[2:]:
            diagnose(tree)
    elif sys.argv[1]=="control":
        capture(0)
    elif sys.argv[1]=="capture":
        for seed in SEEDS:
            if not (RESULTS/f"cycle{seed}.json").exists():
                capture(seed)
