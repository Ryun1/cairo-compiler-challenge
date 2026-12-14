"""Link selected assembler and class clients against an exact cairo-test graph."""
import json
from pathlib import Path
import sys

from link_driver import HERE, cycle, link


def build(name,items):
    tree=cycle.WORK/name
    source={"words":HERE.parent/"u256/words.rs","classes":HERE.parents[1]/"flow/classes.rs"}
    data={"graph":cycle.revision(tree),"compiler":cycle.digest(tree/"target/release/cairo-test"),
          "linker":cycle.digest(HERE.parent/"contracts/link.py"),
          "client":cycle.digest(Path(__file__))}
    for key in items:
        exe=cycle.WORK/(name+"-"+key)
        if exe.exists():
            raise ValueError("Use a new path: "+str(exe))
        libs=link(tree,exe,driver=source[key])
        data[key]={"driver":cycle.digest(exe),"source":cycle.digest(source[key]),"libs":libs}
    assert data["graph"]==cycle.revision(tree)
    assert data["compiler"]==cycle.digest(tree/"target/release/cairo-test")
    return data


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    dest=Path(sys.argv[1])
    if dest.exists():
        raise ValueError("Use a fresh path")
    data=build(sys.argv[2],sys.argv[3:])
    with dest.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
