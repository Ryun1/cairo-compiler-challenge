"""Replay Lean and check the controls and all retained interleaved measurements."""
import json
from pathlib import Path
import sys

from bench_radix import HERE, bench, digest
import classes
import consumer
import core
from measure import verify
import scaling
import signature
import translation

A = ("036fcc751fa8a38ca131edaffebe04caa6687e53", "f17b042a4f659992ec44c128ead182603ffbca29")
B = ("c0aa387ee01e84c293d9b4f0400d6df2f17bc973", "bf1d10689126e55b780017573d0b0ef01a3fc87f")
START = ("f8bc09b8fd32a6452fe9d41485df1f833f7223a9", "16d9a92992e35b9ac58ccdbe94429336c448dde8")
RC = "builtin.range_check_builtin"


def review(root):
    machines = []

    def load(name):
        data = json.loads((root/(name+".json")).read_text())
        if name != "translation":
            machines.append(data["machine"])
        assert set(data["revisions"]) == set("AB")
        start = START if name in ("cumulative", "scaling") else A
        for arm, rev in data["revisions"].items():
            expected = start if arm == "A" or name == "control" else B
            assert (rev["commit"], rev["tree"]) == expected
        return data

    proof = load("translation")
    assert proof["local"] == translation.inputs()
    assert proof["proof"] == translation.check(proof["programs"])
    lengths = dict(widen=(50,4), wide=(32,3), words=(156,9), restore=(75,13),
                   partial=(62,18), checked=(50,50), carry=(51,51))
    old, new = [proof["programs"][arm] for arm in "AB"]
    assert set(old) == set(new) == set(lengths)
    for name, count in lengths.items():
        assert (len(old[name]),len(new[name])) == count
        assert (old[name] == new[name]) == (name in ("carry","checked"))

    sig, repeat, cumulative = map(load, ("sig","sig2","cumulative"))
    assert sig == repeat
    assert sig["inputs"] == cumulative["inputs"]
    assert sig["revisions"]["B"] == cumulative["revisions"]["B"]
    previous = json.loads((HERE.parent/"lanes/cumulative.json").read_text())
    assert previous["inputs"] == sig["inputs"]
    regressions = {
        ("sdk_shrincs_golf::reference_tests::reject_an_altered_reference_signature", "holes", 21688,21690),
        ("sdk_shrincs_golf::reference_tests::verify_a_shallow_top_layer_signature", "holes", 21734,21736),
    }
    for data, counts in ((sig, (8,11)), (cumulative, (12,15))):
        signature.review(data)
        for mode, count in zip(("sha256","blake2s"), counts):
            changes = verify({"samples":data[mode]})
            assert len({name for name,_,_,_ in changes}) == count
            worse = {row for row in changes if row[2] < row[3]}
            assert worse == (regressions if data is sig and mode == "sha256" else set())
            assert data[mode][1] == sig[mode][1]
            compare = 1 if data is sig else 0
            assert data[mode][0] == previous[mode][compare] | {"arm":"A"}
    for mode, expected in (("sha256",(1550091,193483,21951,4111961179)),
                           ("blake2s",(380519,61587,11105,51428190))):
        [row] = [v for k,v in sig[mode][1]["vm"].items() if "::validate_" in k]
        assert tuple(row[k] for k in ("steps",RC,"holes","gas")) == expected
        if mode == "sha256":
            assert row["syscall.Sha256ProcessBlock"] == 4524

    apps, stake = map(load, ("classes","staking"))
    classes.review(apps)
    assert apps["runner"] == digest(HERE.parent/"global/compile.py")
    a,b = [s["classes"] for s in apps["samples"][:2]]
    assert set(a) == set(b) == set(classes.CASES)
    assert {k for k in a if a[k]!=b[k]} == {"sha256","blake2s"}
    for case, sizes in (("sha256", [(33232,37419),(32875,35884)]),
                        ("blake2s", [(33031,37484),(32801,36254)])):
        assert [(t[case]["sierra"],t[case]["bytecode"]) for t in (a,b)] == sizes
        assert a[case]["compiled_hash"] != b[case]["compiled_hash"]
    consumer.review(stake)
    assert stake["samples"][0] == stake["samples"][1] | dict(arm="A")
    for arm in "AB":
        assert proof["revisions"][arm]["tools"]["sierra-compile"] == stake["revisions"][arm]["lower"]

    scaled = load("scaling")
    scaling.review(scaled)
    assert scaled["samples"] == json.loads((HERE.parent/"lanes/scaling.json").read_text())["samples"]
    stock, control, one, two = map(load, ("core","control","one","two"))
    assert not core.review(stock)
    assert one["revisions"] == two["revisions"] == stock["revisions"]
    assert scaled["revisions"]["B"] == one["revisions"]["B"]
    assert control["revisions"]["A"] == control["revisions"]["B"] == one["revisions"]["A"]
    assert not verify(control) and control["samples"][0] == two["samples"][0]
    assert one["application"] and not two["application"] and not control["application"]
    for trial in (control,one,two):
        bench.review(trial)
    assert sorted(verify(one)) == sorted(verify(two))
    assert all(y < x for _,_,x,y in verify(two))
    for i, sample in enumerate(one["samples"]):
        app = {k:v for k,v in sample["vm"].items() if k.startswith("cairo_level_tests::")}
        assert len(app) == 87 and sample["vm"] == app | two["samples"][i]["vm"]
    x,y = [s["vm"] for s in two["samples"][:2]]
    assert len(x) == 14
    checks = dict(widen=9, wide=9, words=30, restore=10, partial=9,
                  top=9, extra=10, mixed=9, log=9)
    for k, old in x.items():
        name = k.split("::")[-1].removeprefix("test_")
        new = y[k]
        if name in ("rollover","overflow","both","carry"):
            assert old == new
        else:
            saved = 9 if name == "later_failure" else checks[name]*64
            assert old.get(RC,0) - new.get(RC,0) == saved
            assert new["steps"] < old["steps"] and new["gas"] < old["gas"]
    assert all(t == machines[0] for t in machines)
    print("Verified wide products and all radix comparisons.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
