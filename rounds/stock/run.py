"""Run the existing class and ERC20 harnesses with the frozen stock baseline."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import classes
import scaling
from measure import WORK, ENV, PROJECT, digest, host, parse, revision
from signature import PIN


def capture(name,out):
    trees={"A":WORK/"base","B":WORK/"equinox"}
    tools={a:WORK/(t.name+"-classes") if name=="classes" else t/"target/release/cairo-test"
           for a,t in trees.items()}
    def pins():
        k="driver" if name=="classes" else "binary"
        return {a:{**revision(t),k:digest(tools[a])} for a,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        if name=="classes":
            data.update(jezero=PIN,local=classes.local(),inputs=classes.prepare(WORK.parents[1]/"starknet-zig",root))
        elif name=="scaling":
            project=WORK/"base"/PROJECT
            source=scaling.source().encode()
            data.update(workload=hashlib.sha256(source).hexdigest(),
                        upstream={n:digest(project/n) for n in [scaling.CONFIG,scaling.SRC]})
            (root/scaling.CONFIG).write_bytes((project/scaling.CONFIG).read_bytes())
            (root/"lib.cairo").write_bytes((project/scaling.SRC).read_bytes()+source)
        else:
            raise ValueError(name)
        for arm in "ABBA":
            def run(*args):
                return subprocess.check_output([tools[arm],*args],cwd=trees[arm],env=ENV,text=True,timeout=300)
            if name=="classes":
                items={}
                for case in classes.CASES:
                    row=json.loads(run(case,root/case))
                    row["selectors"]={k:[e["selector"] for e in v] for k,v in row.pop("entries").items()}
                    row["abi"]=hashlib.sha256(json.dumps(row["abi"],sort_keys=True).encode()).hexdigest()
                    items[case]=row
                sample=dict(arm=arm,classes=items)
            else:
                text=run("--starknet","--print-resource-usage",root)
                sample=dict(arm=arm,vm=parse(text,len(scaling.COUNTS)*len(scaling.OPS)))
            data["samples"].append(sample)
    assert pins()==data["revisions"]
    with out.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    capture(sys.argv[1],Path(sys.argv[2]))
