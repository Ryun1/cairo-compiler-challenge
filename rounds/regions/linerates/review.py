"""Verify the entire changed arithmetic body, release pairs and final billed balances."""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import fixtures
import invoice
import assembled
import sites
import qualify
from fixtures import HERE
from measure import verify

A="900df2e9a036807b1b7c88a20866b99939d477c0"
B="1e933725025334772269118f695d0718a5bc0046"


def load(name):
    return qualify.paired.loaded(HERE,name)


def context():
    files=("../Region.lean","../../fusion/Fusion.lean","../../fusion/Emit.lean","../Emit.lean",
           "../wide/Wide.lean","../wide/Guards.lean","../u256/Word.lean",
           "../commission/Ratio.lean","../weighted/Weighted.lean","Context.lean")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"Check.lean"
        body="\n".join((HERE/name).read_text().removeprefix("import Std\n") for name in files)
        path.write_text("import Std\n"+body)
        output=subprocess.check_output(["lean","-j1","-M1600","-DwarningAsError=true",path],
                                       timeout=300,text=True)
        assert "sorryAx" not in output and "Inline.preserves" in output and "Inline.runtime" in output


def compare(versions):
    data=load("assembled")
    prior=load("../weighted/assembled")
    assert data["sources"]==assembled.sources()
    assert data["programs"].keys()==prior["programs"].keys()==fixtures.CASES.keys()
    for arm,tools in zip("AB",("control_links","links")):
        meta=data["compilers"][arm]
        qualify.paired.graph(meta,versions[arm])
        assert meta["driver"]==load(tools)["words"]["driver"]
    assert data["compilers"]["A"]==prior["compilers"]["B"]
    for case,pair in data["programs"].items():
        src=hashlib.sha256(assembled.fixture(case).encode()).hexdigest()
        assert pair["A"]["source"]==pair["B"]["source"]==src
        here=pair["B"]
        reference=prior["programs"][case]["B"]
        expected=reference["words"][151:]
        pc=[[i-151,n] for i,n in reference["offsets"][11:]]
        hints=reference["hints"][11:]
        print(case,len(pair["A"]["words"]),len(here["words"]),len(hints))
        assert here["words"]==expected and here["offsets"]==pc and here["hints"]==hints
    subprocess.run([sys.executable,"translation.py"],cwd=HERE.parent/"weighted",
                   check=True,timeout=500)


def main():
    versions,machine,changed,neutral,broader,classes=qualify.check(HERE,(A,B),fixtures.source())
    assert changed==[[138,0],[138,0],[138,0],[9,101]]
    assert neutral=={"ceiling_panic","fixed_panic","high_denominator","prior_panic",
                     "retain_product","retain_quotient","unbounded_factor"}
    for name,origin in (("weighted","weighted"),("limbs","limbprices")):
        data=load(name)
        assert data["machine"]==machine and data["revisions"]==versions
        assert data["source"]==load(f"../{origin}/one")["source"]
        broader[name]=qualify.summary(verify(data))
        print(name,broader[name])
    assert not classes
    assert all(all(c==[0,0] for c in counts) for counts in broader.values())
    dispatch=invoice.check(load("billing"),versions,machine,load,qualify)
    assert dispatch==[[5,0],[5,0],[5,0],[0,1]]
    context()
    compare(versions)
    slots=load("sites")
    assert sites.receipt()==slots
    assert [s["kind"] for s in slots["sites"]]==["5","5","6","fixed","fixed"]
    assert all(s["reachable"] for s in slots["sites"])
    assert slots["mutations"]==1764 and slots["kernel_rejected"]==11
    print("Inline ratios passed.")


if __name__=="__main__":
    main()
