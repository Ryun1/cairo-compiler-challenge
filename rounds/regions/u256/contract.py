"""Local dispatch including calldata, storage and result checks, plus actual class sizes."""
import json
from pathlib import Path
import subprocess
import sys

from fixtures import HERE
from measure import ENV, WORK, digest, host, parse, revision, verify

ROOT=HERE/"orders"


def inputs():
    return {n:digest(HERE/n) for n in ("contract.py","orders/cairo_project.toml",
        "orders/lib.cairo","../../flow/classes.rs","../../flow/measure.py","../../flow/link.py")}


def review(data):
    assert data["sources"]==inputs()
    control,one,two=data["trials"]
    assert not verify(control)
    assert control["samples"][0]==control["samples"][1]|dict(arm="A")
    assert one==two and control["samples"][0]==one["samples"][0]
    verify(one)
    old,new=one["samples"][:2]
    for sample in (old,new):
        assert sample["contract"]["unsupported"] is None
        for name,values in sample["vm"].items():
            assert values["syscall.StorageWrite"]==(2 if name.endswith("ceiling") else 4)
            assert values["syscall.StorageRead"]==2*values["syscall.LibraryCall"]==values["syscall.StorageWrite"]+2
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
    trees=dict(A=WORK/"prefixregions",B=WORK/"u256regions")
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-classes")),
                       binary=digest(t/"target/release/cairo-test")) for a,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),sources=inputs(),trials=[])
    for second in ("A","B","B"):
        trial=dict(second=second,samples=[])
        for arm in "ABBA":
            t=trees[second if arm=="B" else "A"]
            def run(cmd):
                return subprocess.check_output(cmd,cwd=t,env=ENV,text=True,timeout=180)
            contract=json.loads(run([WORK/(t.name+"-classes"),"orders",ROOT]))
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
