"""Re-price serialized Sierra from both releases without the selection callback."""
import json
import subprocess
import sys
from pathlib import Path
import tempfile

from bench_affine import HERE, PROGRAMS, fixture
from measure import ENV, WORK, digest, revision

TOOL=WORK/"affine-cost"


def review(data):
    assert data["local"]=={k:digest(HERE/k) for k in ("costs.py","cost.rs")}
    assert data["cases"]=={n:digest(fixture(n)) for n in PROGRAMS}
    for name in PROGRAMS:
        a,b=[data[arm][name] for arm in "AB"]
        for k in ("words","ap","statements"):
            assert 0<=b[k]<=a[k]
        for k in a["tokens"].keys() | b["tokens"].keys():
            assert 0<=b["tokens"].get(k,0)<=a["tokens"].get(k,0)
        assert b["words"]<a["words"] or b["ap"]<a["ap"] or b["tokens"]!=a["tokens"]
        print(name,a,b)


def main(out):
    trees=dict(A=WORK/"capabilities",B=WORK/"affine")
    def pins():
        return {k:dict(**revision(t),compiler=digest(t/"target/release/cairo-compile")) for k,t in trees.items()}
    data=dict(revisions=pins(),tool=digest(TOOL),cases={n:digest(fixture(n)) for n in PROGRAMS},
              local={k:digest(HERE/k) for k in ("costs.py","cost.rs")})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        for arm,t in trees.items():
            files=[]
            for n in PROGRAMS:
                f=Path(tmp)/(n+".sierra")
                subprocess.run([t/"target/release/cairo-compile","-s",fixture(n),f],env=ENV,cwd=t,check=True)
                files.append(f)
            rows=subprocess.check_output([TOOL,*files],text=True).splitlines()
            data[arm]=dict(zip(PROGRAMS,map(json.loads,rows),strict=True))
    assert data["revisions"]==pins() and data["tool"]==digest(TOOL)
    review(data)
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
