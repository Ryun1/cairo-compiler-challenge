"""Recheck narrowed returns, adverse exits, integrated witnesses and deployed sizes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import classes

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite,core,verify


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"Proof.lean"
        files=["signed/Signed.lean","signedjoins/Joins.lean","signedreturn/Exit.lean"]
        src.write_text("\n".join((HERE.parent/f).read_text() for f in files))
        proof=subprocess.check_output(["lean","-DwarningAsError=true",src],text=True)
        assert "sorryAx" not in proof and "SignedReturn.allExits" in proof and "SignedReturn.recover" in proof
        print(proof.splitlines()[-1])
    ref=read("one")
    m,p=ref["machine"],ref["revisions"]
    assert [p[arm]["commit"] for arm in "AB"]==list(classes.PINS.values())
    aa=read("control")
    assert aa["machine"]==m and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==p["A"]
    def check(name,script,count):
        return suite(HERE,name,script,count,p,m)[1]
    delta=check("","signedreturn/fixtures.py",294)
    assert ("cases::cases::accrual_256","steps",22723,9252) in delta
    assert sum(k=="steps" for _,k,_,_ in delta)==258
    assert all(b<a and "::preserve_" not in n for n,k,a,b in delta)
    for name,script,count in [("unsigned","returns/bench_returns.py",11),("wide","wideproduct/fixtures.py",221),
                              ("tail","signedtail/fixtures.py",352),("signed","signed/fixtures.py",318),
                              ("joins","signedjoins/fixtures.py",185),("app","language/examples.py",146)]:
        assert not check(name,script,count)
    d=check("params","signedparams/regions.py",262)
    assert {n.split("::")[-1] for n,*_ in d}=={f"exposures_{i}" for i in (1,2,8,32,96,256)}
    assert all(a-b=={"steps":16,"gas":1950,"builtin.range_check_builtin":5}[k] for n,k,a,b in d)
    cls=read("classes")
    assert cls["machine"]==m
    for arm,k in zip("AB",classes.PINS):
        for field in ("commit","tree","cargo_lock"):
            assert cls["revisions"][k][field]==p[arm][field]
    classes.review(cls)
    lib=read("core")
    assert lib["machine"]==m and lib["revisions"]==p
    assert not core.review(lib)


if __name__=="__main__":
    main()
