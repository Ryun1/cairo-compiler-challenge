"""Check both release comparisons, controls and actual array bytecode."""
import json
from pathlib import Path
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


def reductions(changes):
    values = {}
    for name,field,a,b in changes:
        assert field in ("steps","gas") and a > b
        values.setdefault(name,{})[field] = a-b
    for entry in values.values():
        assert entry["gas"] == 100*entry["steps"]
    return values


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    control, ab = load("control"), load("one")
    assert ab == load("two")
    assert control["inputs"] == ab["inputs"] == load("../radix/sig")["inputs"]
    assert control["revisions"]["A"] == control["revisions"]["B"] == ab["revisions"]["A"]
    for data in (control,ab):
        signature.review(data)
    for mode,n in (("sha256",29406),("blake2s",0)):
        assert not verify({"samples":control[mode]})
        assert ab[mode][0]["vm"] == control[mode][0]["vm"] == load("../radix/sig")[mode][1]["vm"]
        changes = reductions(verify({"samples":ab[mode]}))
        target, = [name for name in ab[mode][0]["vm"] if "::validate_" in name]
        assert changes.get(target,{}).get("steps",0) == n
    artifacts,cases,lib = (load(k) for k in ("classes","fixtures","core"))
    classes.review(artifacts)
    assert artifacts["samples"][0]["classes"] == load("../radix/classes")["samples"][1]["classes"]
    for arm, ref in ab["revisions"].items():
        for data in (artifacts,cases,lib):
            for key in ("tree","commit","cargo_lock"):
                assert data["revisions"][arm][key] == ref[key]
    assert ab["revisions"]["A"]["commit"] == "be2120f8b7bd8a43b1bab66cac445f1ef69fdca3"
    assert ab["revisions"]["B"]["commit"] == "ff49ec253133672e7c065f35a46c499437e6ae3f"
    assert cases["application"]
    fixtures.bench.review(cases)
    changes = reductions(verify(cases))
    assert sum(name.startswith("cairo_level_tests::") for name in changes) == 3
    assert not any("distinct" in name for name in changes)
    assert changes["cases::cases::test_repeated_14"]["steps"] == 13
    assert len(reductions(core.review(lib))) == 23
    assert lib["baseline"] == load("../radix/core")["baseline"]
    subprocess.run([sys.executable,HERE/"check_arrays.py"],check=True)


if __name__ == "__main__":
    main()
