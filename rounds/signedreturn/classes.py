"""Compare reachable signed return layouts at Starknet class boundaries."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK, ENV, digest, host, revision

PINS={"contextual":"24b7d3c6cef2881507b0c02efb104be3ad9a4c8a",
      "signedreturn":"0c9651fc5b59338e9d7e27d596af300d53fe5080"}


def sources():
    out={}
    for k in (32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        for mode in ("product","echo","both","unbounded"):
            helper=f"""#[inline(never)]
fn select(a:{s},b:{t if mode=='unbounded' else s},p:bool)->{t} {{
    if p {{ return a.into(); }} {'b' if mode=='unbounded' else 'b.into()'}
}}"""
            methods=[]
            if mode!="echo":
                methods.append(f"""#[external(v0)]
fn price(self:@ContractState,a:{s},b:{t if mode=='unbounded' else s},x:{s},p:bool)->{t} {{
    let q:{t}=x.into();
    select(a,b,p)*q
}}""")
            if mode in ("echo","both"):
                methods.append(f"""#[external(v0)]
fn echo(self:@ContractState,a:{s},b:{s},p:bool)->{t} {{
    select(a,b,p)
}}""")
            out[f"width_{k}_{mode}"]="#[starknet::contract]\nmod Rates {\n#[storage]\nstruct Storage {}\n"+helper+"\n"+"\n".join(methods)+"\n}\n"
    return out


def check(data,pins,programs,runner):
    if not __debug__:
        raise ValueError("Enable assertions")
    assert data["sources"]==programs
    assert data["driver"]==digest(HERE.parent/"flow/classes.rs")
    assert data["runner"]==digest(Path(runner)) and data["harness"]==digest(Path(__file__))
    assert list(pins)==[s["arm"] for s in data["samples"][:2]]
    assert all(data["revisions"][k]["commit"]==pin for k,pin in pins.items())
    a,b,c,d=data["samples"]
    assert a==d and b==c
    assert a.keys()==b.keys()==set(programs)|{"arm"}
    for name in programs:
        x,y=a[name],b[name]
        assert not x["unsupported"] and not y["unsupported"]
        assert x["abi"] and x["abi"]==y["abi"]
        def selectors(v):
            return {k:[entry["selector"] for entry in vs] for k,vs in v["entries"].items()}
        assert selectors(x)==selectors(y)
        assert len(selectors(x)["EXTERNAL"])==(2 if name.endswith("both") else 1)
        print(name,x["sierra"],y["sierra"],x["bytecode"],y["bytecode"])


def review(data):
    check(data,PINS,sources(),__file__)
    a,b=data["samples"][:2]
    for name in sources():
        if name.endswith(("echo","unbounded")):
            assert a[name]==b[name]


def build(pins,programs,runner):
    trees={k:WORK/(k+"image") for k in pins}
    tools={k:WORK/(k+"-classes") for k in pins}
    def revisions():
        return {k:dict(**revision(t),driver=digest(tools[k])) for k,t in trees.items()}
    data=dict(machine=host(),revisions=revisions(),driver=digest(HERE.parent/"flow/classes.rs"),
              runner=digest(Path(runner)),harness=digest(Path(__file__)),sources=programs,samples=[])
    a,b=pins
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        (root/"cairo_project.toml").write_text('[crate_roots]\nrates = "."\n[config.global]\nedition = "2024_07"\n')
        for k in (a,b,b,a):
            row=dict(arm=k)
            for name,source in programs.items():
                (root/"lib.cairo").write_text(source)
                row[name]=json.loads(subprocess.check_output([tools[k],name,root],cwd=trees[k],env=ENV,timeout=120))
            data["samples"].append(row)
    assert data["revisions"]==revisions()
    return data


if __name__=="__main__":
    trial=build(PINS,sources(),__file__)
    with Path(sys.argv[1]).open("x") as out:
        json.dump(trial,out,sort_keys=True,indent=2)
        out.write("\n")
    review(trial)
