"""Verify release counters, extracted bytecode and arithmetic semantics."""
import json
from pathlib import Path
import subprocess

import examples
import check_fees
from measure import verify

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    aa = load("control")
    ab = load("one")
    assert ab == load("two")
    assert aa["revisions"]["A"] == aa["revisions"]["B"] == ab["revisions"]["A"]
    assert ab["revisions"]["A"]["commit"] == "fbf9cda8207660f167c57b81429b8d4ded5a5fe5"
    assert ab["revisions"]["B"]["commit"] == "4126d91190b77c44152abbc2f437aa4fd0dfb0ed"
    assert aa["samples"][0] == ab["samples"][0] and not verify(aa)
    for data in (aa,ab):
        examples.bench.review(data)
    changes = verify(ab)
    assert len({n for n,k,x,y in changes})==17
    assert all(x>y for n,k,x,y in changes)
    assert {k:(x,y) for n,k,x,y in changes if n.endswith("::pricing_96")} == {
        "steps":(8280,3009), "builtin.range_check_builtin":(1727,480),
        "holes":(286,190), "gas":(961240,336290)}
    shared = load("language")
    assert not verify(shared)
    assert shared["revisions"] == ab["revisions"]
    assert shared["source"] == load("../language/one")["source"]
    assert len(shared["samples"][0]["vm"]) == 146 and shared["application"]
    contract = load("contract")
    assert aa["machine"]==ab["machine"]==shared["machine"]==contract["machine"]
    for arm in "AB":
        for key in ("commit","tree","cargo_lock"):
            assert contract["revisions"][arm][key] == ab["revisions"][arm][key]
    assert contract["proof"]["mutations"]==402
    assert contract["proof"]==check_fees.check(contract)
    result=subprocess.check_output(["lean","-M","710","-DwarningAsError=true",HERE/"Elision.lean"],
                                   text=True,timeout=120)
    assert "sorryAx" not in result and "_native" not in result
    for name in ("division","zeroProduct"):
        assert f"Elision.{name}' depends on axioms" in result
    print(result)


if __name__=="__main__":
    main()
