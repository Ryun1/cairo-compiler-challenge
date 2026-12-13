"""Check source and binary pins, proof receipts and the complete resource comparisons."""
import contextlib
import io
import json
from pathlib import Path
import sys

import bench_returns as cases
import contract
import inspect_tariff
import compact
import sizes
import classes
import consumer
import core
import signature
import translation
from measure import verify, digest

A = ("9956de4c06f1089fd0064e155ba907b687d17023", "ddc2d05eb41c90011a194ce23afcbe4a7870fe27")
B = ("2ffdb73ccf5ebe2a3b49bfd6d74fc66475a25b7e", "c36ad94f4394d360e6576088e46a12556d43ff03")
RC = "builtin.range_check_builtin"


def review(root):
    def load(name):
        data = json.loads((root/(name+".json")).read_text())
        assert set(data["revisions"]) == {"A", "B"}
        for arm, rev in data["revisions"].items():
            assert (rev["commit"], rev["tree"]) == (A if arm == "A" or name == "control" else B)
        return data

    control, one, two = map(load, ("control", "one", "two"))
    for trial in (control, one, two):
        with contextlib.redirect_stdout(io.StringIO()):
            cases.bench.review(trial)
    assert not control["application"] and one["application"] and not two["application"]
    assert not verify(control) and control["samples"][0] == two["samples"][0]
    assert control["revisions"]["B"] == control["revisions"]["A"] == one["revisions"]["A"]
    assert one["revisions"] == two["revisions"]
    for first, second in zip(one["samples"], two["samples"], strict=True):
        assert all(first["vm"][n] == v for n, v in second["vm"].items())
    changes = verify(two)
    assert sorted(verify(one)) == sorted(changes)
    assert all(y < x for _, _, x, y in changes)
    old, new = [r["vm"] for r in two["samples"][:2]]
    assert len(old) == 11 and sum(v["gas"] > new[n]["gas"] for n, v in old.items()) == 9
    for name, a in old.items():
        b = new[name]
        print(name, [(a.get(k, 0), b.get(k, 0)) for k in ("gas", "steps", "holes", RC)])
        if name.endswith(("blocked", "overflow")):
            assert a == b
        elif name.endswith("loop_body"):
            assert a[RC] - b[RC] == 512 and a["steps"] - b["steps"] == 1792
        elif "::check_" in name:
            assert b.get(RC, 0) == {"effects":256, "partial":64}.get(name.split("check_")[1],0)

    measured, policy = map(load, ("sizes", "compact"))
    assert measured["machine"] == one["machine"]
    sizes.review(measured)
    compact.review(policy, measured)
    for name in measured["sources"]:
        a, b = [row[name] for row in measured["samples"][:2]]
        if name.endswith("wide"):
            assert a == b
        else:
            assert a["bytecode"] > b["bytecode"]
    assert len(measured["sources"]) == 15
    tariff = load("tariff")
    assert tariff["machine"] == one["machine"]
    contract.review(tariff)
    inspect_tariff.review(load("inspection"), tariff, policy)
    first, second = tariff["trials"][1]["samples"][:2]
    assert [(t["contract"]["sierra"], t["contract"]["bytecode"])
            for t in (first, second)] == [(501, 861), (501, 814)]
    assert first["contract"]["compiled_hash"] != second["contract"]["compiled_hash"]
    for n, name in ((1, "empty"), (2, "one"), (65, "batch")):
        key = "tariff::tests::" + name
        a, b = first["vm"][key], second["vm"][key]
        assert [a[k] - b[k] for k in ("gas", "steps", RC)] == [740*n, 6*n, 2*n]
        assert a["holes"] == b["holes"]
    assert [t["second"] for t in tariff["trials"]] == ["A","B","B"]
    for arm in "AB":
        assert tariff["revisions"][arm]["binary"] == one["revisions"][arm]["binary"]
        assert tariff["revisions"][arm]["driver"] == measured["revisions"][arm]["driver"]

    stock, sig, repeat, apps, staking = map(load, ("core", "sig", "sig2", "classes", "staking"))
    assert all(t["machine"] == one["machine"] for t in (control, two, stock, sig, repeat, apps, staking))
    assert stock["revisions"] == one["revisions"] and not core.review(stock)
    assert sig == repeat
    signature.review(sig)
    assert not verify(dict(samples=sig["sha256"]))
    assert not verify(dict(samples=sig["blake2s"]))
    assert measured["revisions"] == apps["revisions"]
    assert apps["runner"] == digest(cases.HERE.parent/"global/compile.py")
    classes.review(apps)
    a, b = [r["classes"] for r in apps["samples"][:2]]
    assert set(a) == set(b) == set(classes.CASES)
    assert a == b
    consumer.review(staking)
    a, b = staking["samples"][:2]
    assert a == b | dict(arm="A")
    proof = load("translation")
    assert proof["local"] == translation.inputs()
    for arm in "AB":
        assert proof["revisions"][arm]["tools"]["sierra-compile"] == staking["revisions"][arm]["lower"]
        assert set(proof["programs"][arm]) == set(cases.NAMES)
    assert proof["programs"]["A"]["unknown"] == proof["programs"]["B"]["unknown"]
    assert proof["proof"] == translation.check(proof["programs"]["B"])
    print("Checked six listings and proved six counterexamples for mutated outputs.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv) > 1 else cases.HERE)
