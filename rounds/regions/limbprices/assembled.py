"""Capture full and checked product assemblies with a pinned word assembler."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from fixtures import CASES,HERE,item
from yearly import TREES,cycle

sys.path.insert(0,str(HERE.parent/"weighted"))
from capture import compile_one


def fixture(name,wide):
    source="use core::num::traits::WideMul;\n" if wide else ""
    return source+item(name,wide)+"\n"


def sources():
    return {f:cycle.digest(HERE/f) for f in ("assembled.py","fixtures.py","yearly.py",
             "../weighted/capture.py","../u256/words.rs")}


def pins():
    return {arm:dict(**cycle.revision(tree),driver=cycle.digest(cycle.WORK/(tree.name+"-words")),
                     tools={name:cycle.digest(tree/"target/release"/name)
                            for name in ("cairo-compile","sierra-compile")})
            for arm,tree in TREES.items()}


def rebuild():
    data=dict(compilers=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as temp:
        folder=Path(temp)
        for name in CASES:
            for wide in (False,True):
                label=("full_" if wide else "checked_")+name
                path=folder/(label+".cairo")
                path.write_text(fixture(name,wide))
                rows={a:compile_one(t,path,folder) for a,t in TREES.items()}
                print(label,*(len(r["words"]) for r in rows.values()),flush=True)
                data["programs"][label]=rows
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
    data=rebuild()
    if opts.run:
        with dest.open("x") as out:
            json.dump(data,out,indent=2,sort_keys=True)
            out.write("\n")
    else:
        assert data==json.loads(dest.read_text())
