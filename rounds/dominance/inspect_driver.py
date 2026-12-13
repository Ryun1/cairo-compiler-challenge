"""Link against the exact libraries recorded by the selected release CLI."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

from compile import HERE,WORK,ENV,digest,host,revision,inputs

TREES={"A":WORK/"relation","B":WORK/"domtree"}


def link(tree,src,out):
    release=tree/"target/release"
    deps,meta=release/"deps",release/".fingerprint"
    cli=digest(release/"cairo-compile")
    [owner]=[p for p in deps.glob("cairo_compile-*") if not p.suffix and digest(p)==cli]
    root=meta/owner.name.replace("_","-")/"bin-cairo-compile.json"
    libs={}
    def collect(info,wanted):
        for _,name,_,value in json.loads(info.read_text())["deps"]:
            if name not in wanted:
                continue
            key=value.to_bytes(8,"little").hex()
            [fp]=[p for p in meta.glob(name.replace("_","-")+"-*/lib-"+name) if p.read_text()==key]
            suffix=fp.parent.name.split("-")[-1]
            libs[name]=deps/("lib"+name+"-"+suffix+".rlib")
            if name=="cairo_lang_compiler":
                collect(fp.with_suffix(".json"),{"cairo_lang_filesystem","cairo_lang_sierra_generator"})
    collect(root,{"cairo_lang_compiler","cairo_lang_lowering"})
    assert len(libs)==4
    cmd=["rustc","--edition=2024","-O","-C","overflow-checks=yes","-L","dependency="+str(deps)]
    for name,file in sorted(libs.items()):
        cmd.extend(["--extern",name+"="+str(file)])
    subprocess.run([*cmd,src,"-o",out],check=True,env=ENV,cwd=tree)
    return {k:digest(v) for k,v in libs.items()}


def build(out):
    def pins():
        return {k:dict(**revision(t),cli=digest(t/"target/release/cairo-compile")) for k,t in TREES.items()}
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        src=HERE/"inspect.rs"
        data=dict(machine=host(),revisions=pins(),harness=digest(Path(__file__)),driver=digest(src),
                  deps={k:link(t,src,root/k) for k,t in TREES.items()},samples=[])
        files=[]
        for name,code in inputs():
            if name=="language" or int(name.split("_")[-1])<=256:
                f=root/(name+".cairo")
                f.write_text(code)
                files.append(f)
        data["sources"]={f.stem:digest(f) for f in files}
        for arm in "ABBA"*2:
            row={"arm":arm}
            result=subprocess.check_output([root/arm,*files],cwd=TREES[arm],env=ENV,text=True,timeout=240)
            for line in result.splitlines():
                name,size,count,reps,samples=line.split(" ",4)
                bits=root/(name+".bits")
                row[name]=dict(blocks=int(size),entries=int(count),reps=int(reps),
                               ns=json.loads(samples),matrix=digest(bits))
                bits.unlink()
            data["samples"].append(row)
            print(arm,flush=True)
        assert pins()==data["revisions"]
        with out.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")


def review(path):
    obj=json.loads(path.read_text())
    assert obj["driver"]==digest(HERE/"inspect.rs") and obj["harness"]==digest(Path(__file__))
    items=obj["samples"]
    assert "".join(r["arm"] for r in items)=="ABBA"*2
    assert all(set(r)==set(obj["sources"])|{"arm"} for r in items)
    assert obj["sources"]=={k:hashlib.sha256(s.encode()).hexdigest() for k,s in inputs()
                            if k=="language" or int(k.split("_")[-1])<=256}
    for name in obj["sources"]:
        for key in ("blocks","entries","matrix","reps"):
            assert len({r[name][key] for r in items})==1
        assert all(len(r[name]["ns"])==5 and min(r[name]["ns"])>0 for r in items)
        a,b=[statistics.median(statistics.median(r[name]["ns"])/r[name]["reps"]
                               for r in items if r["arm"]==arm) for arm in "AB"]
        print(name,items[0][name]["blocks"],items[0][name]["entries"],round(a),round(b),round(a/b,2))
    return obj


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    path=Path(sys.argv[1])
    if not path.exists():
        build(path)
    review(path)
