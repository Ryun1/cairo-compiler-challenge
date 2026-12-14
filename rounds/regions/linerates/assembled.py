"""Capture inline standalone assembly without helper roots."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from fixtures import HERE, CASES, item
from measure import WORK, digest, revision
sys.path.insert(0,str(HERE.parent/"weighted"))
from capture import compile_one

TREES=dict(A=WORK/"weighted",B=WORK/"linerates")


def fixture(name):
    return "use core::num::traits::WideMul;\n"+item(name)+"\n"


def sources():
    return {f:digest(HERE/f) for f in ("fixtures.py","assembled.py","../weighted/capture.py",
                                        "../weighted/fixtures.py","../u256/words.rs")}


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
