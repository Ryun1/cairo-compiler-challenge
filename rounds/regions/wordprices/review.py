"""Review the complete u256 product evidence without relinking compilers."""
import sys

import fixtures
import contract
import translation
from fixtures import HERE
sys.path.insert(0,str(HERE.parent/"commission"))
import paired

B="e6208b78a11eabc592d0320eb69ad3e94f341fb7"


def load(name):
    return paired.loaded(HERE,name)


def main():
    neutral={"custom_conversion","masked_overflow","unmasked_input"} | {
        f"{point}_{name}" for point in ("zero","retail","mixed","max") for name in ("opaque","narrow")
    }
    revisions,machine=paired.check(HERE,B,fixtures.source(),78,neutral,
                                  [(67,0),(67,0),(67,0),(59,7)])
    billing=load("billing")
    assert billing["machine"]==machine
    contract.review(billing)
    x,y=billing["trials"][1]["samples"][:2]
    assert all(y["contract"][k]<x["contract"][k] for k in ("sierra","bytecode"))
    for name,a in x["vm"].items():
        b=y["vm"][name]
        if name.endswith("empty"):
            assert a==b
        else:
            assert b["holes"]<=a["holes"] and all(b[k]<a[k] for k in ("steps","gas",paired.RC))
    for arm in "AB":
        row=billing["revisions"][arm]
        paired.graph(row,revisions[arm])
        assert row["binary"]==revisions[arm]["binary"]
        assert row["driver"]==load("classes")["revisions"][arm]["driver"]
        assembled=load("assembled")["compilers"][arm]
        paired.graph(assembled,revisions[arm])
        tools=load("links" if arm=="B" else "control_links")
        paired.link_checks(tools,revisions[arm])
        assert assembled["driver"]==tools["words"]["driver"]
    assert translation.receipt()==load("proof")


if __name__=="__main__":
    main()
