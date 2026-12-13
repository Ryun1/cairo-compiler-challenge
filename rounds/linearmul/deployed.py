"""Link the existing class driver to the exact pinned cairo-test dependencies."""
from pathlib import Path
import json
import sys
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"signedreturn"))
from classes import WORK,ENV,host,revision,digest,check

PINS={"relation":"3bbc7bd241b0b0c60021b5b4139ba4558a79503f",
      "linearmul":"27cd1388fe36bc689ceba77055f3859bc0f631bc"}
DRIVER=HERE.parent/"flow/classes.rs"


def link(tree,out):
    release=tree/"target/release"
    deps,meta=release/"deps",release/".fingerprint"
    cli=digest(release/"cairo-test")
    [owner]=[p for p in deps.glob("cairo_test-*") if not p.suffix and digest(p)==cli]
    root=meta/owner.name.replace("_","-")/"bin-cairo-test.json"
    def dep(entry,crate):
        name=crate if crate=="serde_json" else "cairo_lang_"+crate
        [value]=[n for _,k,_,n in json.loads(entry.read_text())["deps"] if k==name]
        key=value.to_bytes(8,"little").hex()
        [fp]=[p for p in meta.glob((name if name=="serde_json" else name.replace("_","-"))+"-*/lib-"+name) if p.read_text()==key]
        return fp.with_suffix(".json")
    starknet=dep(dep(root,"test_runner"),"starknet")
    libs={}
    for fp in [starknet,*[dep(starknet,t) for t in ("compiler","filesystem","lowering","starknet_classes","serde_json")]]:
        suffix=fp.parent.name.split("-")[-1]
        name=fp.stem.removeprefix("lib-")
        libs[name]=deps/("lib"+name+"-"+suffix+".rlib")
    cmd=["rustc","--edition=2024","-O","-C","overflow-checks=yes","-L","dependency="+str(deps)]
    for name,file in sorted(libs.items()):
        cmd.extend(["--extern",name+"="+str(file)])
    subprocess.run([*cmd,DRIVER,"-o",out],check=True,env=ENV,cwd=tree)
    return {k:digest(v) for k,v in libs.items()}


def sources():
    out={}
    for k in (32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        cases={"cancel":"x*y-u*v+v*u","wrong":"x*y-u*v+u*y","prefix":"x*y+u*v-v*u",
               "branch":"(if a==b {x*y-u*v} else {x*v})+v*u"}
        for name,expr in cases.items():
            out[f"{name}_{k}"]=f"""#[starknet::contract]
mod Ledger {{
    #[storage]
    struct Storage {{}}
    #[external(v0)]
    fn post(self:@ContractState,a:{s},b:{s},c:{s},d:{s})->({t},{t}) {{
        let x:{t}=a.into(); let y:{t}=b.into();
        let u:{t}=c.into(); let v:{t}=d.into();
        ({expr},x*u+y*v)
    }}
}}
"""
    return out


def build(pins,programs,runner):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder=Path(tmp)
        root=folder/"contract"
        root.mkdir()
        trees={k:WORK/k for k in pins}
        dependencies={k:link(t,folder/k) for k,t in trees.items()}
        def revisions():
            return {k:dict(**revision(t),driver=digest(folder/k),binary=digest(t/"target/release/cairo-test")) for k,t in trees.items()}
        data=dict(machine=host(),revisions=revisions(),driver=digest(DRIVER),deps=dependencies,
                  runner=digest(Path(runner)),linker=digest(Path(__file__)),harness=digest(HERE.parent/"signedreturn/classes.py"),
                  sources=programs,samples=[])
        (root/"cairo_project.toml").write_text('[crate_roots]\nledger = "."\n[config.global]\nedition = "2024_07"\n')
        a,b=pins
        for k in (a,b,b,a):
            row=dict(arm=k)
            for name,source in programs.items():
                (root/"lib.cairo").write_text(source)
                row[name]=json.loads(subprocess.check_output([folder/k,name,root],cwd=trees[k],env=ENV,timeout=120))
            data["samples"].append(row)
        assert data["revisions"]==revisions()
        return data


def review(data):
    check(data,PINS,sources(),__file__)
    assert data["linker"]==digest(Path(__file__))
    a,b=data["samples"][:2]
    for name in sources():
        if name.startswith(("wrong_","branch_")):
            assert a[name]==b[name]


if __name__=="__main__":
    data=build(PINS,sources(),__file__)
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data)
