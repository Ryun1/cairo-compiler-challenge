"""Bind the unmodified signature runner to each release dependency graph."""
import json
import shutil
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"commission"))
from link_driver import cycle,link


def build(a,b):
    source=HERE/"../../flow/signature.rs"
    data=dict(source=cycle.digest(source),linker=cycle.digest(HERE/"../contracts/link.py"),graphs={})
    for arm,name in zip("AB",(a,b)):
        if shutil.disk_usage(cycle.WORK).free < 10*2**30:
            raise RuntimeError("Low disk space")
        tree=cycle.WORK/name
        out=cycle.WORK/(name+"-signature")
        if out.exists():
            raise ValueError("Use a fresh path")
        libs=link(tree,out,driver=source)
        data["graphs"][arm]=dict(**cycle.revision(tree),driver=cycle.digest(out),libs=libs)
    return data


if __name__=="__main__":
    [dest,a,b]=sys.argv[1:]
    with Path(dest).open("x") as fp:
        json.dump(build(a,b),fp,indent=2,sort_keys=True)
        fp.write("\n")
