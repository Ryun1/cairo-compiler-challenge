"""Recheck the proofs, inputs, binary identities and all interleaved comparisons."""
import json
from pathlib import Path
import sys

from bench_lanes import bench, HERE, digest
import classes
import consumer
import core
from measure import verify
import payments
import scaling
import signature
import translation

A = ("2ffdb73ccf5ebe2a3b49bfd6d74fc66475a25b7e", "c36ad94f4394d360e6576088e46a12556d43ff03")
B = ("036fcc751fa8a38ca131edaffebe04caa6687e53", "f17b042a4f659992ec44c128ead182603ffbca29")
START = ("f8bc09b8fd32a6452fe9d41485df1f833f7223a9", "16d9a92992e35b9ac58ccdbe94429336c448dde8")
BIT, RC = "builtin.bitwise_builtin", "builtin.range_check_builtin"


def review(root):
    machines = []

    def load(name):
        data = json.loads((root/(name+".json")).read_text())
        if name != "translation":
            machines.append(data["machine"])
        assert set(data["revisions"]) == set("AB")
        start = START if name in ("cumulative", "scaling", "payments") else A
        for arm, rev in data["revisions"].items():
            expected = start if arm == "A" or name == "control" else B
            assert (rev["commit"], rev["tree"]) == expected
        return data

    proof = load("translation")
    assert proof["local"] == translation.inputs()
    assert proof["proof"] == translation.check(proof["programs"]["B"]["paired"])
    for name, lengths in (("paired", [71,41]), ("pair", [131,101])):
        assert [len(proof["programs"][arm][name]) for arm in "AB"] == lengths

    sig, repeat, cumulative = map(load, ("sig","sig2","cumulative"))
    assert sig == repeat
    assert sig["inputs"] == cumulative["inputs"]
    assert sig["revisions"]["B"] == cumulative["revisions"]["B"]
    previous = json.loads((HERE.parent/"flow/application-sig.json").read_text())
    assert previous["inputs"] == sig["inputs"]
    for data, counts in ((sig, (8,0)), (cumulative, (12,14))):
        signature.review(data)
        for m, count in zip(("sha256","blake2s"), counts):
            changes = verify({"samples":data[m]})
            assert len({name for name,_,_,_ in changes}) == count
            assert all(b < a for _,_,a,b in changes)
            assert data[m][1] == sig[m][1]
            if data is cumulative:
                assert data[m][0] == previous[m][0]
    [key] = [k for k in sig["sha256"][0]["vm"] if "::validate_" in k]
    a,b = [s["vm"][key] for s in sig["sha256"][:2]]
    assert a["syscall.Sha256ProcessBlock"] == b["syscall.Sha256ProcessBlock"] == 4524
    assert [a[k]-b[k] for k in (BIT, RC, "steps", "gas")] == [36192,27144,262392,49239216]

    apps, stake = map(load, ("classes","staking"))
    classes.review(apps)
    assert apps["runner"] == digest(HERE.parent/"global/compile.py")
    a,b = [s["classes"] for s in apps["samples"][:2]]
    assert set(a) == set(b) == set(classes.CASES)
    assert [k for k in a if a[k]!=b[k]] == ["sha256"]
    assert [(t["sha256"]["sierra"], t["sha256"]["bytecode"]) for t in (a,b)] == [(33213,37575),(33232,37419)]
    consumer.review(stake)
    assert stake["samples"][0] == stake["samples"][1] | dict(arm="A")
    for arm in "AB":
        assert proof["revisions"][arm]["tools"]["sierra-compile"] == stake["revisions"][arm]["lower"]

    scaled, paid = map(load, ("scaling","payments"))
    assert scaled["revisions"] == paid["revisions"]
    scaling.review(scaled)
    payments.review(paid)
    assert all(y < x for _,_,x,y in verify(paid))
    regular = lambda k: "::payments::" not in k
    assert len({k for k,_,_,_ in verify(paid) if regular(k)}) == 17
    for metric, totals in (("steps", [178357,170197]), ("gas", [66304084,65272564])):
        assert [sum(v[metric] for k,v in row["vm"].items() if regular(k))
                for row in paid["samples"][:2]] == totals
    stock, control, one, two = map(load, ("core","control","one","two"))
    assert not core.review(stock)
    assert one["revisions"] == two["revisions"] == stock["revisions"]
    assert paid["revisions"]["B"] == one["revisions"]["B"]
    assert control["revisions"]["A"] == control["revisions"]["B"] == one["revisions"]["A"]
    assert not verify(control) and control["samples"][0] == two["samples"][0]
    assert one["application"] and not two["application"] and not control["application"]
    for trial in (control,one,two):
        bench.review(trial)
    assert sorted(verify(one)) == sorted(verify(two))
    for i, sample in enumerate(one["samples"]):
        app = {k:v for k,v in sample["vm"].items() if k.startswith("cairo_level_tests::")}
        assert len(app) == 87 and sample["vm"] == app | two["samples"][i]["vm"]
        assert all(paid["samples"][1]["vm"][k] == v for k,v in app.items())
    x,y = [s["vm"] for s in two["samples"][:2]]
    assert len(x) == 9
    for k, old in x.items():
        name = k.split("::test_")[-1]
        new = y[k]
        if name in ("paired","pair","odd","effects","repeated"):
            assert old[BIT]-new[BIT] == 96*4 and old[RC]-new[RC] == 96*3
            assert new["steps"] < old["steps"] and new["gas"] < old["gas"]
        else:
            assert old == new
    assert all(t == machines[0] for t in machines)
    print("Rechecked full receipts and paired CASM template.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
