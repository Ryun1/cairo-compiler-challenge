"""Attribute steps with a fresh cairo-test profile. Keep aggregate libfunc costs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import ENV, WORK, host, digest, revision, parse


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def one(source, test):
    # Isolate the selected test without changing the functions being called.
    prefix=source.split("#[test]")[0]
    [line]=[x for x in source.splitlines() if x.startswith("fn "+test+"(")]
    return prefix+"#[test]\n"+line+"\n"


def capture(trees, cases):
    def versions():
        return {arm:dict(**revision(tree),binary=digest(tree/"target/release/cairo-test"))
                for arm,tree in trees.items()}
    meta=dict(revisions=versions(),machine=host(),driver=digest(Path(__file__)),
              source={name:sha(src) for name,src in cases.items()},runs=[])
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        src=Path(t)/"single.cairo"
        for arm in "ABBA":
            tree=trees[arm]
            sample={}
            for name,source in cases.items():
                src.write_text(source)
                text=subprocess.check_output([tree/"target/release/cairo-test","--single-file",
                    "--print-resource-usage","-r","cairo",src],env=ENV,text=True,cwd=tree,timeout=180)
                vm=parse(text,1)["single::single::"+name]
                group=text.split("Weight by generic libfunc:\n")[1].split("Weight by ")[0]
                pairs=re.findall(r"^  libfunc (\w+): (\d+)$",group,re.M)
                assert pairs and len(pairs)==len(dict(pairs))
                sample[name]=dict(resources=vm,profile={k:int(v) for k,v in pairs})
            meta["runs"].append([arm,sample])
    assert versions()==meta["revisions"]
    return meta


def verify(meta,ref,cases):
    if not __debug__:
        raise ValueError("Enable assertions")
    assert meta["driver"]==digest(Path(__file__))
    assert meta["machine"]==ref["machine"] and meta["revisions"]==ref["revisions"]
    assert meta["source"]=={n:sha(s) for n,s in cases.items()}
    runs=meta["runs"]
    assert [a for a,_ in runs]==list("ABBA") and runs==runs[::-1]
    for (arm,items),sample in zip(runs,ref["samples"],strict=True):
        assert arm==sample["arm"] and cases.keys()==items.keys()
        for name,row in items.items():
            vm=sample["vm"]["cases::cases::"+name]
            assert row["resources"]==vm
            print(arm,name,vm["steps"],*[row["profile"].get(k,0) for k in ("array_append","store_temp")])


def run(folder,trees,cases,mode):
    path=folder/"profile.json"
    if mode=="capture":
        with path.open("x") as f:
            json.dump(capture(trees,cases),f,sort_keys=True,indent=2)
            f.write("\n")
    else:
        verify(json.loads(path.read_text()),json.loads((folder/"one.json").read_text()),cases)


if __name__=="__main__":
    base=HERE.parent/"loopfamily"
    sys.path.insert(0,str(base))
    from fixtures import source
    name="test_debit_226"
    run(base,dict(A=WORK/"rangecursor", B=WORK/"loopfamily"),{name:one(source(),name)},
        sys.argv[1] if len(sys.argv)>1 else "check")
