"""Check the same images through a standalone Sierra compiler and an extracting assembler."""
from pathlib import Path
import json
import subprocess
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"sumproof"))
import collector
from collector import WORK,ENV,collect,capture,digest,revision,sources
from link import link

TREE=WORK/"blocks"
OUT=WORK/"blockrun"


def build():
    link(TREE,OUT/"compile",HERE/"frontend.rs")
    with patch.object(capture,"HERE",collect.HERE):
        capture.link(TREE,OUT/"asm")


def one(name,src,width):
    def run(*args):
        return subprocess.run(args,cwd=TREE,env=ENV,check=True,text=True,capture_output=True)
    path=OUT/(name+".cairo")
    path.write_text(src)
    prog=run(OUT/"compile",str(width),path).stdout
    path=path.with_suffix(f".{width}.sierra")
    path.write_text(prog)
    image=run(OUT/"asm",path)
    data=collect.parse(prog,image.stdout,image.stderr)
    asm=path.with_suffix(".casm")
    run(TREE/"target/release/sierra-compile",path,asm)
    if asm.read_text()!=data["casm"]:
        raise ValueError("Standalone CASM differs")
    return data


if __name__=="__main__":
    build()
    for w in (1,8,16):
        name="sum32_64"
        data=one(name,sources()[name],w)
        (OUT/f"image{w}.json").write_text(json.dumps(data))
        print(w,len(data["words"]))


def collect_all(dest):
    if not __debug__:
        raise ValueError("Enable assertions")
    inputs=("../tailproof/assemble.rs","../tailproof/collect.py","../translation/capture.py",
            "../sumproof/collector.py","frontend.rs","images.py")
    def pins():
        return dict(**revision(TREE),backend=digest(TREE/"target/release/sierra-compile"),
                    frontend=digest(OUT/"compile"),extractor=digest(OUT/"asm"),
                    inputs={f:digest(HERE/f) for f in inputs})
    build()
    result=dict(pins=pins(),order=[1,8,16,16,8,1],sources=sources(),cases={},digests=[])
    for w in result["order"]:
        trial={}
        for name,src in sources().items():
            data=one(name,src,w)
            trial[name]={"words":data["words"],"hints":data["hints"]}
        assert result["cases"].setdefault(str(w),trial)==trial
        import hashlib
        result["digests"].append(hashlib.sha256(json.dumps(trial,sort_keys=True).encode()).hexdigest())
        print(w,result["digests"][-1],flush=True)
    assert result["pins"]==pins()
    with dest.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=1)
        f.write("\n")
