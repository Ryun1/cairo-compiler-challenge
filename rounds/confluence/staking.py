"""Link the stock benchmark to the pinned release CLI dependencies."""
import sys
import json
from pathlib import Path

import link
from link import HERE,consumers
sys.path.insert(0,str(HERE.parent/"regions/relationindex"))
import edits
import runtime_staking


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    build=HERE/"staking-link.json"
    if "--build" in sys.argv:
        name="confluence"
        tree=consumers.WORK/name
        out=tree.parent/(name+"-staking")
        assert not out.exists() and not build.exists()
        libs=edits.link(tree,out,HERE.parent/"flow/staking.rs")
        data=dict(libs=libs,source=consumers.digest(Path(edits.__file__)),driver=consumers.digest(out))
        with build.open("x") as f:
            json.dump(data,f,sort_keys=True,indent=2)
            f.write("\n")
        return
    def read(n):
        return edits.read(HERE/(n+".json"))
    info=edits.read(build)
    assert info["source"]==consumers.digest(Path(edits.__file__))
    assert all(info["libs"][k]==v for k,v in read("link")["compiler"]["libs"].items())
    row=read("staking-one")
    assert row==read("staking-two")
    assert row["revisions"]["B"]["driver"]==info["driver"]
    app=read("app-one")
    assert row["machine"]==app["machine"]
    assert row["revisions"]["A"]==edits.read(HERE.parent/"certified/staking-one.json")["revisions"]["A"]
    assert all(row["revisions"]["B"][k]==app["revisions"]["B"][k] for k in ("commit","tree","cargo_lock"))
    runtime_staking.review(row)


if __name__=="__main__":
    main()
