"""Check source and binary pins, proof receipts and the complete resource comparisons."""
import contextlib
import io
import json
from pathlib import Path
import sys

import bench_products as cases
import budget
import compact
import sizes
import classes
import consumer
import core
import signature
import translation
from measure import verify, digest

A = ("4243fdf4e0fb52f980ad9b194ab85b184edbcfeb", "874e48647879fcffb6385e30e021192965817fd0")
B = ("9956de4c06f1089fd0064e155ba907b687d17023", "ddc2d05eb41c90011a194ce23afcbe4a7870fe27")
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
    assert len(old) == 16 and sum(v["gas"] > new[n]["gas"] for n, v in old.items()) == 12
    for case in cases.PACKETS:
        key = "cases::cases::check_" + case
        a, b = old[key], new[key]
        assert a[RC] == 768 and b.get(RC, 0) == 0
        print(case, [(a.get(k, 0), b.get(k, 0)) for k in ("gas", "steps", "holes", RC)])
    for n in (0, 1, 2, 64, 256):
        key = "cases::cases::recur_" + str(n)
        assert [old[key][k]-new[key][k] for k in ("gas","steps",RC)] == [740*n, 6*n, 2*n]
    for case in ("varying", "preserves_wide", "unrestricted"):
        key = "cases::cases::" + case
        assert old[key] == new[key]

    measured, policy = map(load, ("sizes", "compact"))
    assert measured["machine"] == one["machine"]
    sizes.review(measured)
    compact.review(policy, measured)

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
    bounds = load("budget")
    budget.review(bounds)
    assert proof["revisions"] == bounds["revisions"]
    assert proof["local"] == translation.inputs()
    for arm in "AB":
        assert proof["revisions"][arm]["tools"]["sierra-compile"] == staking["revisions"][arm]["lower"]
        assert set(proof["programs"][arm]) == set(cases.NAMES)
    assert proof["programs"]["A"]["changing"] == proof["programs"]["B"]["changing"]
    assert proof["proof"] == translation.check(proof["programs"]["B"])
    print("Checked four reachable caller/callee pairs and rejected four mutations.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv) > 1 else cases.HERE)
