"""Check frozen comparisons and run the independent bytecode checker."""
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


def unit_savings(changes):
    by_test={}
    for n,k,x,y in changes:
        assert x>y
        by_test.setdefault(n,{})[k]=x-y
    for delta in by_test.values():
        assert delta=={"steps":delta["steps"],"builtin.range_check_builtin":delta["steps"]}
    return {k:v["steps"] for k,v in by_test.items()}


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    a,tests,ordinary,library,compiled,accounts=map(load,("control","fixtures","one","core","classes","first"))
    assert tests==load("repeat") and ordinary==load("two") and accounts==load("second")
    assert not verify(a) and a["samples"][0]==tests["samples"][0]
    assert a["revisions"]["A"]==a["revisions"]["B"]==tests["revisions"]["A"]
    for data in (a,tests):
        fixtures.bench.review(data)
    assert ordinary["revisions"]==tests["revisions"]==library["revisions"]
    for arm,tree,pin in (("A","singlepath","747151948d9fd89ac6d2a0861a3863ba33507590"),
                         ("B","multipath","27dcf9c805fd008789cb0eb91aa499218b964542")):
        rev=ordinary["revisions"][arm]
        assert rev["commit"]==pin
        for data in (compiled,accounts):
            assert data["revisions"][arm]["tree"]==rev["tree"]
        assert load("encoded")[tree]["revision"]["tree"]==rev["tree"]
    savings=unit_savings(verify(tests))
    assert savings=={"cases::cases::test_"+name:32 for name in
                     ("bytes","decimal","uneven","huge","edge","cuts")} | {
                     "cases::cases::test_interleaved":64}
    assert not verify(ordinary)
    print("core:",unit_savings(core.review(library)))
    classes.review(compiled)
    signature.review(accounts)
    for m,n in (("sha256",9049),("blake2s",178)):
        changes=unit_savings(verify({"samples":accounts[m]}))
        target,=[k for k in changes if "::validate_" in k]
        assert changes[target]==n
    subprocess.run([sys.executable,HERE/"check.py"],check=True)
    subprocess.run([sys.executable,HERE.parent/"language/review.py",HERE],check=True)


if __name__=="__main__":
    main()
