"""Deployment footprint with only narrow, only wide, or both callers reachable."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import images
from capture import WORK, ENV, digest, host, revision

HERE=Path(__file__).resolve().parent
PINS={"spectrum":"c06331688d5c1b677c9b4969c330dbb34461ab03",
      "signedparams":"5de351274a90fd34a73004f52cbef796a7dc28b8"}


def sources():
    out={}
    for name,src in images.sources().items():
        if not name.startswith("root_"):
            continue
        k=int(name.split("_")[1])
        w={32:8,64:16,128:32}[k]
        helper=src.split("pub fn apply")[0]
        ret="("+",".join([f"i{k}"]*6)+")"
        for mode in ("narrow","wide","both"):
            methods=[]
            if mode!="wide":
                methods.append(f"""#[external(v0)]
fn narrow(self:@ContractState,a:i{w},b:i{w},c:i{w},d:i{w})->{ret} {{
    terms(a.into(),b.into(),c.into(),d.into())
}}""")
            if mode!="narrow":
                methods.append(f"""#[external(v0)]
fn wide(self:@ContractState,a:i{k},b:i{k},c:i{k},d:i{k})->{ret} {{
    terms(a,b,c,d)
}}""")
            out[f"width_{k}_{mode}"]="#[starknet::contract]\nmod Rates {\n#[storage]\nstruct Storage {}\n"+helper+"\n".join(methods)+"\n}\n"
    return out


def review(data):
    if not __debug__:
        raise ValueError("Enable assertions")
    assert data["sources"]==sources()
    assert data["driver"]==digest(HERE.parent/"flow/classes.rs")
    assert data["runner"]==digest(Path(__file__))
    assert all(data["revisions"][k]["commit"]==pin for k,pin in PINS.items())
    a,b,c,d=data["samples"]
    assert a==d and b==c and a["arm"]=="spectrum" and b["arm"]=="signedparams"
    for name in sources():
        x,y=a[name],b[name]
        assert not x["unsupported"] and not y["unsupported"]
        assert x["abi"] and x["abi"]==y["abi"]
        def selectors(v):
            return {k:[entry["selector"] for entry in vs] for k,vs in v["entries"].items()}
        assert selectors(x)==selectors(y)
        assert len(selectors(x)["EXTERNAL"])==(2 if name.endswith("both") else 1)
        if name.endswith("wide"):
            assert x==y
        print(name,x["sierra"],y["sierra"],x["bytecode"],y["bytecode"])


def build():
    trees={k:WORK/(k+"image") for k in PINS}
    tools={k:WORK/(k+"-classes") for k in PINS}
    def pins():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data=dict(machine=host(),revisions=pins(),driver=digest(HERE.parent/"flow/classes.rs"),
              runner=digest(Path(__file__)),sources=sources(),samples=[])
    a,b=PINS
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        (root/"cairo_project.toml").write_text('[crate_roots]\nrates = "."\n[config.global]\nedition = "2024_07"\n')
        for k in (a,b,b,a):
            row=dict(arm=k)
            for name,source in sources().items():
                (root/"lib.cairo").write_text(source)
                row[name]=json.loads(subprocess.check_output([tools[k],name,root],cwd=trees[k],env=ENV,timeout=120))
            data["samples"].append(row)
    assert data["revisions"]==pins()
    return data


if __name__=="__main__":
    trial=build()
    with Path(sys.argv[1]).open("x") as out:
        json.dump(trial,out,sort_keys=True,indent=2)
        out.write("\n")
    review(trial)
