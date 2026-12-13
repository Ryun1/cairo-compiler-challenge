"""Compare fresh and reused project states with failed parses, edits and undo."""
from client import HERE, ARMS, PINS, cycle, edits
import hashlib
import json
import tempfile
import subprocess
import sys
from pathlib import Path
DRIVER=HERE/"diagnostics.rs"
PRELUDE=cycle.HERE/"client.rs"
PATH=HERE/"diagnostics.json"
COUNT=6


def hashes():
    return [cycle.digest(p) for p in [DRIVER,PRELUDE,Path(edits.__file__),Path(__file__)]]


def build():
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as path:
        tmp=Path(path)
        cycle.FOLDER=tmp
        driver=tmp/"diagnostics.rs"
        pre=PRELUDE.read_text().split("fn main()")[0].replace("use std::time::Instant;","")
        driver.write_text(pre+DRIVER.read_text())
        deps={k:edits.link(cycle.WORK/n,tmp/n,driver) for k,n in ARMS.items()}
        pins=cycle.pins(ARMS)
        data=dict(source=hashes(),pins=pins,deps=deps,machine=cycle.host(),observations=[])
        for k,mode in [("A","fresh"),("A","reuse"),("B","reuse"),("B","fresh")]:
            tree=cycle.WORK/ARMS[k]
            proc=subprocess.Popen([tmp/ARMS[k],mode,str(COUNT)],cwd=tree,env=cycle.ENV,
                                  stdout=subprocess.PIPE,text=True)
            rows=[]
            for line in proc.stdout:
                i,n,d,obj=json.loads(line)
                d=d.replace(str(tree),"$TREE")
                assert i==len(rows) and (obj or d.strip())
                rows.append([n,d,hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest() if obj else None])
            assert proc.wait()==0 and len(rows)==20*COUNT
            data["observations"].append([k,mode,rows])
            print(k,mode,len(rows),flush=True)
        assert cycle.pins(ARMS)==pins
    return data


def verify(data):
    assert data["source"]==hashes()
    ref=edits.read(HERE/"results/manifest.json")
    assert data["deps"]==ref["deps"] and data["machine"]==ref["machine"]
    for k,n in ARMS.items():
        assert data["pins"][k]["commit"]==PINS[n]
        assert all(v==ref["pins"][k][j] for j,v in data["pins"][k].items() if j!="binary")
    obs=data["observations"]
    assert [x[:2] for x in obs]==[["A","fresh"],["A","reuse"],["B","reuse"],["B","fresh"]]
    rows=obs[0][2]
    assert len(rows)==20*COUNT
    for k,mode,cases in obs:
        assert cases==rows,(k,mode,[i for i,(x,y) in enumerate(zip(rows,cases)) if x!=y][:8])
    for i,(n,d,h) in enumerate(rows):
        p=i%20
        assert (h is not None)==(p in (0,5,10,14,15,18,19))
        if h is None:
            assert "error" in d
        if p in (5,10,14):
            assert h==rows[i-p+5][2] and h!=rows[0][2]
        elif h:
            assert h==rows[0][2]
    assert len(set(h for _,_,h in rows if h))==COUNT+1
    print(len(rows),"states",sum(not h for _,_,h in rows),"failed as expected")


if __name__=="__main__":
    from pathlib import Path
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if "--capture" in sys.argv:
        data=build()
        with PATH.open("x") as file:
            json.dump(data,file,sort_keys=True,indent=2)
            file.write("\n")
    verify(edits.read(PATH))
