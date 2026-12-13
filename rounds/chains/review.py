"""Review application controls and repeatability, including exact per-test savings."""
from pathlib import Path
import json
import subprocess
import sys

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
    control, ab, repeat = (load(k) for k in ("control","one","two"))
    assert ab == repeat
    assert control["inputs"] == ab["inputs"] == load("../radix/sig")["inputs"]
    assert control["revisions"]["A"] == control["revisions"]["B"] == ab["revisions"]["A"]
    for data in (control,ab):
        signature.review(data)
    for mode, saved in (("sha256",13581),("blake2s",2540)):
        assert not verify({"samples":control[mode]})
        assert ab[mode][0]["vm"] == control[mode][0]["vm"] == load("../radix/sig")[mode][1]["vm"]
        a,b = ab[mode][:2]
        assert a["statements"] == b["statements"]
        for name,old in a["vm"].items():
            new = b["vm"][name]
            n = old["steps"]-new["steps"]
            assert n >= 0
            expected = dict(old)
            if n:
                expected["steps"] -= n
                expected["builtin.range_check_builtin"] -= n
            assert expected == new
            if "::validate_" in name:
                assert n == saved
    artifacts, cases, library = (load(k) for k in ("classes","fixtures","core"))
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"] == load("../radix/classes")["samples"][1]["classes"]
    for arm, ref in ab["revisions"].items():
        for data in (artifacts,cases,library):
            for key in ("tree","commit","cargo_lock"):
                assert data["revisions"][arm][key] == ref[key]
    assert ab["revisions"]["A"]["commit"] == "c0aa387ee01e84c293d9b4f0400d6df2f17bc973"
    assert ab["revisions"]["B"]["tree"] == "7a718e1a45852593562b03d701809c5798102298"
    assert cases["application"]
    fixtures.bench.review(cases)
    assert sorted((name.split("::")[-1], field, x-y) for name,field,x,y in verify(cases)) == sorted(
        (f"test_{name}",field,n) for name,n in (("mixed",128),("quotient",64),("remainder",64))
        for field in ("steps","builtin.range_check_builtin"))
    changes = core.review(library)
    assert library["baseline"] == load("../radix/core")["baseline"]
    assert len(changes) == 22 and len({name for name, *_ in changes}) == 10
    assert all(old > new for _,_,old,new in changes)
    target = "core::test::sha256_test::test_sha256_byte_array"
    assert all(name == target or field in ("steps","builtin.range_check_builtin")
               for name,field,_,_ in changes)
    swapped = load("same_root")
    assert [(r["root"],r["arm"]) for r in swapped] == [("radix","B"),("divapps","A")]
    for row in swapped:
        expected = library["baseline"][target].copy()
        if row["arm"] == "B":
            expected.update({field:new for name,field,_,new in changes if name == target})
        out = row["output"].replace("740 filtered out;", "0 filtered out;")
        assert signature.parse(out,1) == {target:expected}
    isolated, sig = load("isolated"), load("isolated_sig")
    assert isolated["revision"]["tree"] == "985f464d6db417155e9fbcfb41c3cb9f63336443"
    assert sig["revisions"]["B"]["tree"] == isolated["revision"]["tree"]
    assert {**sig,"revisions":ab["revisions"]} == ab
    expected = library["baseline"][target].copy()
    for counter in ("steps","builtin.range_check_builtin"):
        expected[counter] -= 14
    assert signature.parse(isolated["output"].replace("740 filtered out;", "0 filtered out;"),1) == {target:expected}
    subprocess.run([sys.executable,HERE/"validate_backend.py"],check=True)


if __name__ == "__main__":
    main()
