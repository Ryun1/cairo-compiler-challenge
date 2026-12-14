"""Local dispatch including calldata, storage and result checks, plus actual class sizes."""
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"linearmul"))
import deployed
from measure import ENV, WORK, digest, host, parse, revision, verify

ROOT=HERE.parent/"crest/billing"


def inputs():
    return {n:digest(HERE/n) for n in ("contract.py","../crest/billing/cairo_project.toml",
        "../crest/billing/lib.cairo","../flow/classes.rs","../flow/measure.py","../linearmul/deployed.py")}


def review(data):
    if not __debug__:
        raise ValueError("Enable assertions")
    assert data["sources"]==inputs()
    earlier=json.loads((HERE.parent/"crest/dispatch.json").read_text())
    assert data["revisions"]["A"]==earlier["revisions"]["B"]
    assert data["libraries"]["A"]==earlier["libraries"]["B"]
    assert earlier["sources"]["../flow/classes.rs"]==inputs()["../flow/classes.rs"]
    control,one,two=data["trials"]
    assert not verify(control)
    assert control["samples"][0]==control["samples"][1]|dict(arm="A")
    assert [t["second"] for t in data["trials"]]==["A","B","B"]
    assert one==two and control["samples"][0]==one["samples"][0]
    verify(one)
    old,new=one["samples"][:2]
    for sample in (old,new):
        assert sample["contract"]["unsupported"] is None
        for name,values in sample["vm"].items():
            assert values["syscall.StorageWrite"]==(1 if name.endswith("single") else 2)
            assert values["syscall.StorageRead"]==values["syscall.LibraryCall"]==values["syscall.StorageWrite"]+1
    x,y=[row["contract"] for row in (old,new)]
    assert x["abi"]==y["abi"] and x["abi"]
    def selectors(row):
        return {k:[entry["selector"] for entry in v] for k,v in row["entries"].items()}
    assert selectors(x)==selectors(y) and len(selectors(x)["EXTERNAL"])==2
    for field in ("bytecode","sierra","compiled_hash"):
        print(field,x[field],y[field])
    for case in old["vm"]:
        print(case,old["vm"][case],new["vm"][case])


def main(out):
    trees=dict(A=WORK/"crest",B=WORK/"rebalance")
    earlier=json.loads((HERE.parent/"crest/dispatch.json").read_text())
    tools={"crest":WORK/"crest-billing-class","rebalance":WORK/"rebalance-billing-class"}
    assert digest(tools["crest"])==earlier["revisions"]["B"]["driver"]
    if tools["rebalance"].exists():
        raise ValueError("Use a fresh driver")
    libraries=dict(A=earlier["libraries"]["B"],B=deployed.link(trees["B"],tools["rebalance"]))
    def pins():
        return {a:dict(**revision(t),driver=digest(tools[t.name]),
                       binary=digest(t/"target/release/cairo-test")) for a,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),sources=inputs(),libraries=libraries,trials=[])
    for second in ("A","B","B"):
        trial=dict(second=second,samples=[])
        for arm in "ABBA":
            t=trees[second if arm=="B" else "A"]
            def run(cmd):
                return subprocess.check_output(cmd,cwd=t,env=ENV,text=True,timeout=180)
            contract=json.loads(run([tools[t.name],"billing",ROOT]))
            counters=parse(run([t/"target/release/cairo-test","--print-resource-usage","--starknet",ROOT]),5)
            trial["samples"].append(dict(arm=arm,contract=contract,vm=counters))
        data["trials"].append(trial)
    assert pins()==data["revisions"]
    review(data)
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
