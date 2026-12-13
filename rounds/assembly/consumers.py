"""Link unchanged release drivers with the exact compiler crates of the pinned CLI."""
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import digest,ENV,WORK,revision,host

PIN="58f09a382cfbcec9d5509559f2ec3d7192d3beda"


def library(tree):
    release=tree/"target/release"
    deps,meta=release/"deps",release/".fingerprint"
    exe=digest(release/"cairo-test")
    [binary]=[p for p in deps.glob("cairo_test-*") if not p.suffix and digest(p)==exe]
    root=meta/binary.name.replace("_","-")/"bin-cairo-test.json"
    def child(file,crate):
        name=crate if crate=="serde_json" else "cairo_lang_"+crate
        [value]=[n for _,k,_,n in json.loads(file.read_text())["deps"] if k==name]
        key=value.to_bytes(8,"little").hex()
        prefix=name if name=="serde_json" else name.replace("_","-")
        [fp]=[p for p in meta.glob(prefix+"-*/lib-"+name) if p.read_text()==key]
        return fp.with_suffix(".json")
    runner=child(root,"test_runner")
    starknet=child(runner,"starknet")
    files=[runner,starknet,child(runner,"test_plugin")]
    files+=[child(starknet,c) for c in ("compiler","filesystem","lowering","starknet_classes","serde_json")]
    libs={}
    for fp in files:
        suffix=fp.parent.name.split("-")[-1]
        name=fp.stem.removeprefix("lib-")
        libs[name]=deps/("lib"+name+"-"+suffix+".rlib")
    return libs


def link(tree,output,driver,libs):
    if output.exists():
        raise ValueError("Use a fresh driver path")
    cmd=["rustc","--edition=2024","-O","-C","overflow-checks=yes","-L","dependency="+str(tree/"target/release/deps")]
    for name,file in sorted(libs.items()):
        cmd.extend(["--extern",name+"="+str(file)])
    subprocess.run([*cmd,driver,"-o",output],check=True,env=ENV,cwd=tree)


def build(name):
    tree=WORK/name
    assert revision(tree)["commit"]==PIN
    libs=library(tree)
    def pins():
        return dict(**revision(tree),binary=digest(tree/"target/release/cairo-test"),
                    libs={k:digest(v) for k,v in libs.items()})
    data=dict(machine=host(),compiler=pins(),source=digest(Path(__file__)))
    for k in ("classes","signature"):
        out=WORK/(name+"-"+k)
        driver=HERE.parent/"flow"/(k+".rs")
        link(tree,out,driver,libs)
        data[k]=dict(binary=digest(out),driver=digest(driver))
    assert data["compiler"]==pins()
    return data


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    data=build("assembly")
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
