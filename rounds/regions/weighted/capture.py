"""Capture and reproduce standalone assemblies for each admitted scale."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import tempfile

from fixtures import HERE, CASES, item
from ledger import TREES
from measure import ENV, WORK, digest, revision


def fixture(name):
    body=(HERE/"controls.cairo").read_text().split("#[inline(never)]",1)[0]
    return body+item(name)+"\n"


def sources():
    return {f:digest(HERE/f) for f in ("fixtures.py","controls.cairo","capture.py","../u256/words.rs")}


def compile_one(tree,file,folder):
    sierra,casm=folder/"share.sierra",folder/"share.casm"
    for cmd in (("cairo-compile","-s",file,sierra),("sierra-compile",sierra,casm)):
        subprocess.run([tree/"target/release"/cmd[0],*cmd[1:]],cwd=tree,env=ENV,
                       check=True,timeout=240)
    assembly=json.loads(subprocess.check_output([WORK/(tree.name+"-words"),sierra],
                          cwd=tree,env=ENV,text=True,timeout=240))
    if assembly["casm"]!=casm.read_text():
        raise ValueError("Assembler mismatch")
    return dict(source=digest(file),sierra=digest(sierra),casm=digest(casm),
                words=list(map(int,assembly["words"])),offsets=assembly["hints"],
                hints=re.findall(r"^%\{.*?%\}",assembly["casm"],re.M|re.S))


def rebuild():
    def pins():
        return {k:dict(**revision(tree),driver=digest(WORK/(tree.name+"-words")),
                       tools={name:digest(tree/"target/release"/name)
                              for name in ("cairo-compile","sierra-compile")})
                for k,tree in TREES.items()}
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        folder=Path(temp)
        for name in CASES:
            path=folder/("price_"+name+".cairo")
            path.write_text(fixture(name))
            outputs={a:compile_one(tree,path,folder) for a,tree in TREES.items()}
            print(name,*(len(o["words"]) for o in outputs.values()),flush=True)
            data["programs"][name]=outputs
    assert data["compilers"]==pins() and data["sources"]==sources()
    return data


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p=argparse.ArgumentParser()
    p.add_argument("--run",type=Path)
    opts=p.parse_args()
    dest=opts.run or HERE/"assembled.json"
    if opts.run and dest.exists():
        raise ValueError("Use a fresh path")
    evidence=rebuild()
    if opts.run:
        with dest.open("x") as out:
            json.dump(evidence,out,indent=2,sort_keys=True)
            out.write("\n")
    else:
        assert evidence==json.loads(dest.read_text())
