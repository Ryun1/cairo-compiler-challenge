"""Check proof receipts, release identity, repeated counters and downstream artifacts."""
import json
import contextlib
import io
from unittest.mock import patch

import bench_affine
import classes
import consumer
import core
import costs
import signature
import translation
from bench_affine import HERE
from measure import verify,digest

A=("72046497258d0767c988aa2a0e360807827fad78","d0fc2d56a5f706a086ae375fc795ccccdf2be442")
B=("1af0652ceaad9b0ad59b4bb04c89e2b61425200c","7c1dc57cfd659cd124897fee667a12673f770dfb")


def load(name):
    data=json.loads((HERE/(name+".json")).read_text())
    for arm in "AB":
        row=data["revisions"][arm]
        expected=A if arm=="A" or name in ("control","staking-control") else B
        assert (row["commit"],row["tree"])==expected
    return data


def focused():
    control,one,two=[load(n) for n in ("control","one","two")]
    for data in (control,one,two):
        with patch.object(bench_affine.bench, "source", bench_affine.source), contextlib.redirect_stdout(io.StringIO()):
            bench_affine.review(data)
        assert data["machine"]==one["machine"]
    assert one["application"] and not two["application"] and not control["application"]
    assert one["revisions"]==two["revisions"]
    assert control["revisions"]["A"]==control["revisions"]["B"]==one["revisions"]["A"]
    assert not verify(control) and control["samples"][0]==two["samples"][0]
    assert len(control["samples"][0]["vm"])==37
    for first,second in zip(one["samples"],two["samples"],strict=True):
        assert all(first["vm"][n]==v for n,v in second["vm"].items())
    assert sorted(verify(one))==sorted(verify(two))
    assert all(new<old for _,_,old,new in verify(two))
    changes={n for n,k,_,_ in verify(two) if k=="gas"}
    assert len(changes)==34
    for n in ("overflow","underflow","product_overflow"):
        assert "cases::cases::"+n not in changes
    for name in bench_affine.PROGRAMS:
        def totals(row):
            selected=[row["vm"][f"cases::cases::{name}_{i}"] for i in range(0,256,64)]
            return [sum(case[key] for case in selected) for key in ("gas","steps","holes")]
        print(name,*[totals(r) for r in two["samples"][:2]])
    return one


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    one=focused()
    stock,sig,contracts=[load(name) for name in ("core","sig","classes")]
    assert one["revisions"]==stock["revisions"]
    assert not core.review(stock)
    signature.review(sig)
    for mode in signature.MODES:
        assert not verify(dict(samples=sig[mode]))
    assert contracts["runner"]==digest(HERE.parent/"global/compile.py")
    classes.review(contracts)
    assert contracts["samples"][0]["classes"]==contracts["samples"][1]["classes"]
    proof=load("translation")
    assert proof["inputs"]==translation.inputs()
    assert proof["proof"]==translation.check(proof["B"])
    prices=load("costs")
    costs.review(prices)
    for arm in "AB":
        assert prices["revisions"][arm]["compiler"]==proof["revisions"][arm]["tools"]["cairo-compile"]
    trials=[load("staking-"+n) for n in ("control","one","two")]
    consumer.review(trials)
    before,after=[s["artifact"] for s in trials[1]["samples"][:2]]
    for key in ("canonical","casm","functions","statements","lines","bytes"):
        assert before[key]==after[key]
    for arm in "AB":
        assert trials[1]["revisions"][arm]["lower"]==proof["revisions"][arm]["tools"]["sierra-compile"]
    assert all(one["machine"]==entry["machine"] for entry in [stock,sig,contracts,*trials])


if __name__=="__main__":
    main()
