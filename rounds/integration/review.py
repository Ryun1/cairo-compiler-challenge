"""Recheck broad execution, artifacts, consumers and interleaved cost controls."""
import json
from pathlib import Path
import subprocess
import sys

import artifacts
import consumer
import signature
import classes
import core
from measure import verify

HERE=Path(__file__).resolve().parent


def get(name):
    return json.loads((HERE/(name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    apps=get("one")
    assert apps==get("two") and get("first")==get("second")
    assert apps["samples"][0]["vm"]==get("../language/control")["samples"][0]["vm"]
    changes=verify(apps)
    assert all(x>y for _,_,x,y in changes)
    assert len({n for n,k,x,y in changes if k=="steps"})==45
    assert ("cases::cases::invoice_96","steps",5996,2727) in changes
    assert ("cairo_level_tests::erc20_test::test_erc20_transfer","steps",350,321) in changes
    lib=get("core")
    assert lib["revisions"]==apps["revisions"]
    deltas=core.review(lib)
    assert [(n,x,y) for n,k,x,y in deltas if k=="steps" and y>x]==[
        ("core::test::fmt_test::test_format_debug",11049,11152)]
    assert sum(1 for n,k,x,y in deltas if k=="steps" and x>y)==80
    for name in ("classes","first","staking-one","staking-two","consumer"):
        data=get(name)
        for arm,pin in apps["revisions"].items():
            assert data["revisions"][arm]["tree"]==pin["tree"]
            assert data["machine"]==apps["machine"]
    assert apps["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert apps["revisions"]["B"]["commit"]=="359688554fe4456c42cae1730ba5c16304d8e0d0"
    classes.review(get("classes"))
    signature.review(get("first"))
    artifacts.check(get("artifacts"))
    consumer.review(get("consumer"))
    for driver in ("review","staking"):
        subprocess.run([sys.executable,HERE.parent/"language"/(driver+".py"),HERE],check=True)


if __name__=="__main__":
    main()
