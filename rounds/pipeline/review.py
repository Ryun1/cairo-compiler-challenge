"""Validate the merged compiler and account for all adverse movements."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"flow"))
import scaling
from measure import verify
import classes
import core
import signature

HERE = Path(__file__).resolve().parent
SUITES = {
    "debits": (69, "regions/debits/fixtures.py"),
    "numerals": (63, "numerals/examples.py"),
    "language": (146, "language/examples.py"),
    "products": (49, "elision/products/bench_products.py"),
    "balances": (11, None),
    "transfers": (44, "balances/loops/examples.py"),
    "u256": (56, "regions/u256/fixtures.py"),
}


def load(name):
    return json.loads((HERE/(name+".json")).read_text())


def pins(data, base):
    assert data["machine"]==base["machine"]
    for arm in ("A","B"):
        for key in ("commit","tree","cargo_lock"):
            assert data["revisions"][arm][key]==base["revisions"][arm][key]


def check_scaling(base):
    data=load("first-scaling")
    assert data==load("second-scaling")
    pins(data,base)
    verify(data)
    assert data["workload"]==hashlib.sha256(scaling.source().encode()).hexdigest()
    assert data["upstream"]==load("../flow/budget-vm")["upstream"]
    counts=scaling.COUNTS
    for sample in data["samples"][:2]:
        vm=sample["vm"]
        arm=sample["arm"]
        assert len(vm)==len(counts)*2
        for op in ("transfer","read"):
            rows=[vm[f"cairo_level_tests::scaling::{op}_{n}"] for n in counts]
            offset=int(op=="read")
            if offset:
                assert rows[:2]==[data["samples"][0]["vm"][
                    f"cairo_level_tests::scaling::read_{n}"] for n in (0,1)]
            start,second=rows[offset:offset+2]
            keys=set.union(*(set(row) for row in rows))
            marginal={k:second.get(k,0)-start.get(k,0) for k in keys}
            for n,row in zip(counts[offset:],rows[offset:]):
                assert all(row.get(k,0)==start.get(k,0)+(n-offset)*marginal[k] for k in keys)
            calls={"syscall.CallContract":1,"syscall.StorageRead":2}
            if op=="transfer":
                calls.update({"syscall.EmitEvent":1,"syscall.GetExecutionInfo":1,
                              "syscall.StorageRead":4,"syscall.StorageWrite":4})
            assert {k:v for k,v in marginal.items() if k.startswith("syscall.") and v}==calls
            assert marginal["steps"]==dict(transfer=dict(A=350,B=308),read=dict(A=166,B=153))[op][arm]
            print(op,arm,"steps", [r["steps"] for r in rows],"marginal",sorted(marginal.items()))


def main():
    if not __debug__:
        raise ValueError("Enable assertions")

    base=load("language-one")
    assert base["revisions"]["A"]["commit"]=="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
    assert base["revisions"]["B"]["commit"]=="07fe781fb2be8a7b4ab25533af8860ee6c7b6ed6"
    control=load("control")
    assert not verify(control)
    assert control["source"]==base["source"] and control["machine"]==base["machine"]
    assert control["revisions"]["A"]==control["revisions"]["B"]==base["revisions"]["A"]
    assert control["samples"][0]==base["samples"][0]
    for key,(count,src) in SUITES.items():
        d=load(key+"-one")
        assert d==load(key+"-two")
        pins(d,base)
        assert d["revisions"]==base["revisions"]
        if src:
            rendered=subprocess.check_output([sys.executable,"-c",
                "import runpy,sys;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",
                HERE.parent/src])
            assert hashlib.sha256(rendered).hexdigest()==d["source"]
        else:
            first=load("../balances/one")
            for item in ("source","erc20","project"):
                assert d[item]==first[item]
        rows=d["samples"]
        assert len(rows[0]["vm"])==count
        changes=verify(d)
        increases=[(n,x,y) for n,k,x,y in changes if k=="gas" and y>x]
        assert increases==([
            ("cases::cases::converted_failure",4010,4810),
            ("cases::cases::converted_words",9620,10420),
        ] if key=="debits" else [])
        if key=="language":
            assert all(y<x for n,k,x,y in changes)
            assert ("cairo_level_tests::erc20_test::test_erc20_transfer","steps",350,307) in changes
            for prefix in ("cases::","cairo_level_tests::"):
                for r in rows[:2]:
                    tests=[v for n,v in r["vm"].items() if n.startswith(prefix)]
                    print(prefix,len(tests),r["arm"],*[sum(t.get(k,0) for t in tests)
                          for k in ("steps","holes","gas","builtin.range_check_builtin")])
        if key=="products":
            assert ("cases::cases::invoice_96","steps",17784,2829) in changes
        if key=="u256":
            assert ("cases::cases::full_carry_linear_15","steps",2678,766) in changes
        print(key,Counter((k,y>x) for n,k,x,y in changes))
        for n,k,x,y in changes:
            if y>x:
                assert (k=="holes" or key in ("u256","debits") and "::early_" in n
                        or key=="debits" and n.split("::")[-1].startswith(("converted_","minimum_","middle_debit_3","mixed_first")))
                print("increase",n,k,x,y)
    check_scaling(base)
    sig=load("sig-one")
    assert sig==load("sig-two")
    pins(sig,base)
    signature.review(sig)
    artifacts=load("classes")
    pins(artifacts,base)
    classes.review(artifacts)
    lib=load("core")
    pins(lib,base)
    print("core",Counter((k,y>x) for n,k,x,y in core.review(lib)))


if __name__=="__main__":
    main()
