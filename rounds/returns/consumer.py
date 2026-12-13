"""Static staking artifacts from fresh builds. No timer comparison."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import staking_setup
from measure import WORK, ENV, digest, host, revision


def local():
    return {k:digest(HERE/k) for k in ("consumer.py","../flow/staking_setup.py","../flow/staking.rs","../flow/link.py")}


def review(data):
    assert data["local"]==local()
    assert json.loads(json.dumps(data["project"]["pins"]))=={k:list(v) for k,v in staking_setup.pins().items()}
    rows=data["samples"]
    assert "".join(x["arm"] for x in rows)=="ABBA"
    assert rows[0]==rows[3] and rows[1]==rows[2]
    for row in rows[:2]:
        print("staking",row)


def main(out):
    trees={"A":WORK/"aggregate","B":WORK/"returns"}
    def pins():
        return {a:dict(**revision(t),driver=digest(WORK/(t.name+"-staking")),
                       lower=digest(t/"target/release/sierra-compile"),
                       common=digest(t/"tests/benches/common/mod.rs")) for a,t in trees.items()}
    inputs=staking_setup.verify()
    data=dict(machine=host(),project=inputs,revisions=pins(),local=local(),samples=[])
    for arm in "ABBA":
        t=trees[arm]
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            root=Path(d)
            subprocess.run([WORK/(t.name+"-staking"),staking_setup.ROOT,root],cwd=t,env=ENV,check=True,timeout=300)
            casm=root/"out.casm"
            subprocess.run([t/"target/release/sierra-compile",root/"original.sierra",casm],cwd=t,env=ENV,check=True,timeout=300)
            src=root/"program.sierra"
            data["samples"].append(dict(arm=arm,sierra=digest(src),casm=digest(casm),
                sierra_lines=len(src.read_bytes().splitlines()),casm_lines=len(casm.read_bytes().splitlines())))
    assert data["revisions"]==pins() and inputs==staking_setup.verify()
    review(data)
    with out.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
