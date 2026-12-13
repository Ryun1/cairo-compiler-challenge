"""Compare managed snapshot implementations on the identical edit streams."""
from pathlib import Path
import json
from statistics import median
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"recompile"))
import client
sys.path.insert(0,str(HERE.parent/"recompile"))
import diagnostics
from client import cycle, edits

ARMS={"A":"recompile","B":"snapshotorder"}
BASELINE={"A":"assembly","B":"snapshotorder"}
COMMIT="f54a80749e4a8015db4428cb5ae4684cd7b2be19"
REFERENCE=client.HERE/"results"
PRIOR=edits.read(REFERENCE/"manifest.json")
SEEDS=tuple(range(461,491,3))


def sources():
    return [cycle.digest(Path(p)) for p in (__file__,edits.__file__,client.__file__,cycle.__file__,
                                           diagnostics.__file__,diagnostics.DRIVER,diagnostics.PRELUDE)]


def save(file,data):
    with file.open("x") as fp:
        json.dump(data,fp,sort_keys=True,separators=(",",":"))
        fp.write("\n")


def capture(root):
    root.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        cycle.FOLDER=Path(tmp)
        # Reuse the two exact releases from the earlier captures.
        for k,n in client.ARMS.items():
            saved=cycle.WORK/"recompilerun"/"linked"/n
            assert cycle.digest(saved)==PRIOR["pins"][k]["binary"]
            (cycle.FOLDER/n).symlink_to(saved)
        deps=edits.link(cycle.WORK/"snapshotorder",cycle.FOLDER/"snapshotorder")
        data=dict(machine=cycle.host(),source=sources(),libs=deps,cli=cycle.digest(
            cycle.WORK/"snapshotorder"/"target/release/cairo-test"),pins=cycle.pins(ARMS))
        save(root/"manifest.json",data)
        cycle.run(root,ARMS.copy(),"bulk",480,0,True)
        for i,n in enumerate(SEEDS):
            for mapping in ([ARMS,BASELINE] if i%2==0 else [BASELINE,ARMS]):
                cycle.run(root/mapping["A"],mapping.copy(),"bulk",480,n)
        cycle.run(root,ARMS.copy(),"cycle",12,0,True)
        for n in SEEDS:
            cycle.run(root,ARMS.copy(),"cycle",12,n)
    diagnostics.ARMS=ARMS
    errors=diagnostics.build()
    save(root/"errors.json",errors)


def stats(root,mode,pins,control=False):
    seeds=(0,) if control else SEEDS
    runs=[]
    for i in seeds:
        data=edits.read(root/f"{mode}{i}.json")
        assert data["machine"]==PRIOR["machine"] and data["pins"]==pins
        assert data["mode"]==mode and data["seed"]==i and data["control"]==control
        assert data["steps"]==(480 if mode=="bulk" else 12) and data["order"]=="ABBA"
        cycle.validate(data)
        runs.append(data["samples"])
    def report(label,f):
        values=[tuple(median(f(s) for s,k in zip(row,"ABBA") if k==arm) for arm in "AB") for row in runs]
        print(root.name,mode,len(seeds),label,*(round(median(c),4) for c in zip(*values)),sum(x>y for x,y in values))
    report("RSS MB",lambda s:s["rss"]/1e6)
    report("warm ms",lambda s:median(r[2] for r in s["values"][1:])/1e6)
    if mode=="cycle":
        report("cold ms",lambda s:s["values"][0][2]/1e6)
    else:
        for k,idx in [("membership",(2,3,5,6,7,9,10,11)),("steady",(0,1,4,8))]:
            report(k,lambda s:median(r[0] for i,r in enumerate(s["values"]) if i and i%12 in idx)/1e6)


def review(root):
    source="\n".join(p.read_text() for p in (client.HERE/"Index.lean",HERE/"Slots.lean"))
    proof=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],text=True,input=source)
    assert "sorryAx" not in proof and "Managed.surviving" in proof and "Managed.no_collision" in proof
    data=edits.read(root/"manifest.json")
    assert data["source"]==sources() and data["machine"]==PRIOR["machine"]
    pins=data["pins"]
    assert pins["A"]==PRIOR["pins"]["B"] and pins["B"]["commit"]==COMMIT
    assert set(data["libs"])==set(PRIOR["deps"]["B"])
    for mode in ("bulk","cycle"):
        stats(root,mode,{"A":pins["A"],"B":pins["A"]},True)
    stats(root/"assembly","bulk",dict(A=PRIOR["pins"]["A"],B=pins["B"]))
    stats(root/"recompile","bulk",pins)
    stats(root,"cycle",pins)
    ref=edits.read(client.HERE/"diagnostics.json")
    errors=edits.read(root/"errors.json")
    assert errors["machine"]==ref["machine"] and errors["source"]==ref["source"]
    assert errors["observations"]==ref["observations"]
    assert errors["deps"]==dict(A=ref["deps"]["B"],B=data["libs"])
    for k in "AB":
        assert all(errors["pins"][k][f]==v for f,v in pins[k].items() if f!="binary")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    dest=HERE/"results"
    if len(sys.argv)>1:
        dest=Path(sys.argv[1])
        capture(dest)
    review(dest)
