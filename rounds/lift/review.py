"""Check source and binary pins, proof receipts and the complete resource comparisons."""
import contextlib
import io
import json
from pathlib import Path
import sys

import bench_lift as cases
import classes
import consumer
import core
import signature
import translation
from measure import verify, digest

A = ("2019de76937d4b3b846c8c59a844788cde7467ef", "20be7ae1839a223d5c4c7545ab35686380accce0")
B = ("4243fdf4e0fb52f980ad9b194ab85b184edbcfeb", "874e48647879fcffb6385e30e021192965817fd0")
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
    assert len(old) == 21 and all(v["gas"] > new[n]["gas"] for n, v in old.items())
    for case in cases.CASES:
        key = "cases::cases::check_" + case + "_0"
        a, b = old[key], new[key]
        assert b.get(RC, 0) == {"partial": 64, "residue": 384}.get(case, 0)
        print(case, [(a.get(k, 0), b.get(k, 0)) for k in ("gas", "steps", "holes", RC)])

    stock, sig, repeat, apps, staking = map(load, ("core", "sig", "sig2", "classes", "staking"))
    assert all(t["machine"] == one["machine"] for t in (control, two, stock, sig, repeat, apps, staking))
    assert stock["revisions"] == one["revisions"] and not core.review(stock)
    assert sig == repeat
    signature.review(sig)
    assert not verify(dict(samples=sig["sha256"]))
    changed = verify(dict(samples=sig["blake2s"]))
    assert len({n for n, k, _, _ in changed if k == "gas"}) == 10
    assert all(y < x and k in {"gas", "steps", "holes", RC} for _, k, x, y in changed)
    assert apps["runner"] == digest(cases.HERE.parent/"global/compile.py")
    classes.review(apps)
    a, b = [r["classes"] for r in apps["samples"][:2]]
    assert set(a) == set(b) == set(classes.CASES)
    assert {n for n in a if a[n] != b[n]} == {"blake2s"}
    assert a["blake2s"]["bytecode"] > b["blake2s"]["bytecode"]
    assert a["blake2s"]["sierra"] < b["blake2s"]["sierra"]
    consumer.review(staking)
    a, b = staking["samples"][:2]
    assert a == b | dict(arm="A")
    proof = load("translation")
    assert proof["local"] == translation.inputs()
    for arm in "AB":
        assert proof["revisions"][arm]["tools"]["sierra-compile"] == staking["revisions"][arm]["lower"]
        assert set(proof["programs"][arm]) == set(cases.CASES)
    assert proof["proof"] == translation.check(proof["programs"]["B"])
    print("Checked eight candidate listings and rejected six mutations.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(Path(sys.argv[1]) if len(sys.argv) > 1 else cases.HERE)
