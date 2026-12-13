"""Check benchmark provenance, equivalence receipts and both paths of each comparison."""
import contextlib
import io
import json
from pathlib import Path
import sys
import subprocess
import tempfile

import bench_fusion as cases
import classes
import consumer
import contract
import core
import signature
import translation
from measure import verify, digest

A=("1af0652ceaad9b0ad59b4bb04c89e2b61425200c","7c1dc57cfd659cd124897fee667a12673f770dfb")
B=("2019de76937d4b3b846c8c59a844788cde7467ef","20be7ae1839a223d5c4c7545ab35686380accce0")
RC="builtin.range_check_builtin"


def review(root):
    def load(n):
        d=json.loads((root/(n+".json")).read_text())
        pins=d["revisions"] if n!="translation" else {"B":d["compiler"]}
        for k,v in pins.items():
            assert (v["commit"],v["tree"])==(A if k=="A" or n=="control" else B)
        return d

    control,one,two=[load(n) for n in ("control","one","two")]
    for trial in (control,one,two):
        with contextlib.redirect_stdout(io.StringIO()):
            cases.bench.review(trial)
    assert not control["application"] and one["application"] and not two["application"]
    assert not verify(control) and control["samples"][0]==two["samples"][0]
    assert control["revisions"]["B"]==control["revisions"]["A"]==one["revisions"]["A"]
    assert one["revisions"]==two["revisions"]
    for first,second in zip(one["samples"],two["samples"],strict=True):
        assert all(first["vm"][n]==v for n,v in second["vm"].items())
    assert sorted(verify(one))==sorted(verify(two))
    old,new=[r["vm"] for r in two["samples"][:2]]
    assert len(old)==100
    for op,w,n in translation.CASES:
        for mode in ("success","first","last"):
            key="cases::cases::"+mode+"_"+cases.name(op,w,n)
            a,b=old[key],new[key]
            assert a["gas"]>b["gas"] and a["holes"]>=b["holes"]
            if mode=="first":
                assert a[RC]==b[RC]==1
                assert (b["steps"]>a["steps"])==(n>=7)
            else:
                assert b[RC]==(32 if mode=="success" else 1)
                assert a[RC]==n*b[RC] and b["steps"]<a["steps"]
            if w==32:
                print(key,[(a[k],b[k]) for k in ("gas","steps","holes",RC)])
    for n in ("observable","cancellation","reverse_underflow","wide_overflow"):
        key="cases::cases::"+n
        assert old[key]==new[key]

    stock,sig,apps,staking,invoices=[load(n) for n in ("core","sig","classes","staking","invoices")]
    assert all(t["machine"]==one["machine"] for t in (control,two,stock,sig,apps,staking,invoices))
    assert stock["revisions"]==one["revisions"]
    changes=core.review(stock)
    assert len({r[0] for r in changes})==2 and all(b<a for _,_,a,b in changes)
    print("corelib",changes)
    signature.review(sig)
    for mode in signature.MODES:
        assert not verify(dict(samples=sig[mode]))
    assert apps["runner"]==digest(cases.HERE.parent/"global/compile.py")
    classes.review(apps)
    assert apps["samples"][0]["classes"]==apps["samples"][1]["classes"]
    consumer.review(staking)
    a,b=staking["samples"][:2]
    assert a==b|dict(arm="A")
    contract.review(invoices)
    assert [t["second"] for t in invoices["trials"]]==["A","B","B"]
    for arm in "AB":
        assert invoices["revisions"][arm]["binary"]==one["revisions"][arm]["binary"]
        assert invoices["revisions"][arm]["driver"]==apps["revisions"][arm]["driver"]
    with tempfile.TemporaryDirectory() as d:
        file=Path(d)/"Check.lean"
        file.write_text("\n".join((cases.HERE/n).read_text() for n in ("Fusion.lean","Guards.lean")))
        report=subprocess.check_output(["lean","-DwarningAsError=true",file],text=True,timeout=90)
        assert "sorryAx" not in report and report.count("depends on axioms")==8
    proof=load("translation")
    assert proof["local"]==translation.inputs()
    assert proof["compiler"]["tools"]["sierra-compile"]==staking["revisions"]["B"]["lower"]
    assert proof["proof"]==translation.check(proof["programs"])
    print("Checked 32 exact listings and rejected five mutations.")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv)>1 else cases.HERE)
