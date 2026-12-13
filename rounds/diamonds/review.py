"""Audit controls, matched compiler pins, independent fixtures and tradeoffs."""
import json
from pathlib import Path
import subprocess

import fixtures
import classes
import core
import signature
from measure import verify

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    baseline = "ff49ec253133672e7c065f35a46c499437e6ae3f"
    candidate = "d83ac0f5cefea612bf988caff826020e99ce5b14"
    a, b = load("control"), load("one")
    assert b == load("two")
    assert a["inputs"] == b["inputs"] == load("../lengths/one")["inputs"]
    assert a["revisions"]["A"] == a["revisions"]["B"] == b["revisions"]["A"]
    for data in (a,b):
        signature.review(data)
    for mode,delta in (("sha256",25103),("blake2s",870)):
        assert not verify({"samples":a[mode]})
        assert b[mode][0]["vm"] == a[mode][0]["vm"] == load("../lengths/one")[mode][1]["vm"]
        changes = verify({"samples":b[mode]})
        target, = [name for name in b[mode][0]["vm"] if "::validate_" in name]
        assert {k:x-y for n,k,x,y in changes if n==target} == {"steps":delta,"gas":delta*100}
    artifacts,control,cases,lib = (load(k) for k in ("classes","aa","fixtures","core"))
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"] == load("../lengths/classes")["samples"][1]["classes"]
    for arm, ref in b["revisions"].items():
        assert ref["commit"] == (baseline if arm=="A" else candidate)
        for data in (artifacts,cases,lib):
            assert data["machine"] == b["machine"]
            for key in ("tree","commit","cargo_lock"):
                assert data["revisions"][arm][key] == ref[key]
    assert cases["application"] and control["application"]
    assert cases == load("again")
    assert control["revisions"]["A"] == control["revisions"]["B"] == cases["revisions"]["A"]
    assert not verify(control) and control["samples"][0] == cases["samples"][0]
    fixtures.bench.review(cases)
    ds = verify(cases)
    assert all(x>y for _,_,x,y in ds)
    assert len({n for n,k,_,_ in ds if k=="steps"}) == 8
    assert ("cases::cases::parse_3","steps",64,52) in ds
    delta = core.review(lib)
    assert len({n for n,k,x,y in delta if k=="steps" and x>y}) == 10
    assert {n for n,k,x,y in delta if y>x} == {"core::test::sha256_test::test_sha256_byte_array"}
    assert {k:y-x for n,k,x,y in delta if y>x} == {
        "builtin.range_check_builtin":47,"gas":61070,"steps":669}
    subprocess.run(["lean","-DwarningAsError=true",HERE/"Thread.lean"],check=True)


if __name__ == "__main__":
    main()
