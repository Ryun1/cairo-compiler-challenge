"""Cross-check arithmetic cases, same-build controls and consumer costs."""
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


def load(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    aa, cases, lang, lib, artifacts, accounts = map(load, ("control","fixtures","one","core","classes","first"))
    assert cases == load("again") and lang == load("two") and accounts == load("second")
    assert aa["revisions"]["A"] == aa["revisions"]["B"] == cases["revisions"]["A"]
    assert not verify(aa) and aa["samples"][0]==cases["samples"][0]
    for data in (aa,cases):
        fixtures.bench.review(data)
    assert cases["revisions"] == lang["revisions"] == lib["revisions"]
    assert lang["samples"][0]["vm"] == load("../indexing/one")["samples"][1]["vm"]
    for arm,ref in cases["revisions"].items():
        assert ref["commit"] == {"A":"674e76b401ae3aafb5fa064624e951f6ff86075e",
                                 "B":"fbf9cda8207660f167c57b81429b8d4ded5a5fe5"}[arm]
        for data in (accounts,artifacts):
            assert data["revisions"][arm]["tree"] == ref["tree"]
    assert len(cases["samples"][0]["vm"]) == 22
    changes = verify(cases)
    assert len({n for n,k,x,y in changes})==17
    assert all(y<x for n,k,x,y in changes)
    for width in (8,16,32,64,128):
        for kind,builtin,count in (("bits","bitwise",(18,6)),("split","range_check",(48,24) if width==128 else (36,18)),
                                   ("constant","range_check",(36,18))):
            assert (f"cases::cases::test_{kind}_u{width}",f"builtin.{builtin}_builtin",*count) in changes
    assert len({n for n,k,x,y in core.review(lib)})==9 and all(y<x for n,k,x,y in core.review(lib))
    assert len(verify(lang))==9
    for name,k,x,y in verify(lang):
        assert name.startswith("cases::cases::unpack_")
        assert x-y == int(name.rsplit("_",1)[-1])*{"gas":1620,"steps":12,"builtin.range_check_builtin":6}[k]
    classes.review(artifacts)
    signature.review(accounts)
    for m,delta in (("sha256",(212,208,-82)),("blake2s",(1448,744,-782))):
        changes = verify({"samples":accounts[m]})
        target, = [n for n in accounts[m][0]["vm"] if "::validate_" in n]
        diff = {k:x-y for n,k,x,y in changes if n==target}
        assert tuple(diff[k] for k in ("steps","builtin.range_check_builtin","holes")) == delta
    subprocess.run(["lean","-DwarningAsError=true",HERE/"Reuse.lean"],check=True)
    subprocess.run([sys.executable,HERE.parent/"language/review.py",HERE],check=True)


if __name__=="__main__":
    main()
