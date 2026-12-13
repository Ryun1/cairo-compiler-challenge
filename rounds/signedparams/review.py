"""Signed specialization. Treat code footprint as a separate cost."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

import contracts
import compact
import images

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite, core, verify


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"Combined.lean"
        parts=["signed/Signed.lean","aggregate/Product.lean","signedparams/Arguments.lean"]
        src.write_text("import Std\n"+"\n".join((HERE.parent/f).read_text().removeprefix("import Std\n") for f in parts))
        out=subprocess.check_output(["lean","-DwarningAsError=true",src],text=True)
        assert "sorryAx" not in out and "SignedArgs.widen" in out and "SignedArgs.preserves" in out
        print(out.splitlines()[-1])
    ref=read("one")
    m,p=ref["machine"],ref["revisions"]
    assert [p[arm]["commit"] for arm in "AB"]==list(contracts.PINS.values())
    aa=read("control")
    assert aa["machine"]==m and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==p["A"]
    def check(name,script,count):
        return suite(HERE,name,script,count,p,m)[1]
    delta=check("","signedparams/regions.py",262)
    assert ("cases::cases::exposures_256","steps",177307,18465) in delta
    assert sum(1 for _,f,a,b in delta if f=="gas" and b<a)==212
    assert all(b<a or f=="holes" for _,f,a,b in delta)
    assert not check("forced","signedparams/fixtures.py",327)
    for name,script,count in [("wide","wideproduct/fixtures.py",221),("mul","signedmul/fixtures.py",287),
                              ("signed","signed/fixtures.py",318),("joins","signedjoins/fixtures.py",185),
                              ("app","language/examples.py",146)]:
        assert not check(name,script,count)
    lib=read("core")
    assert lib["machine"]==m and lib["revisions"]==p
    assert not core.review(lib)
    asm=read("images")
    cls=read("contracts")
    assert asm["machine"]==cls["machine"]==m
    for arm,k in zip("AB",contracts.PINS):
        for field in ("commit","tree","cargo_lock"):
            assert asm["revisions"][arm][field]==cls["revisions"][k][field]==p[arm][field]
    images.review(asm,contracts.PINS)
    contracts.review(cls)
    cli=read("compact")
    for arm in "AB":
        for field in ("commit","tree","cargo_lock"):
            assert cli["revisions"][arm][field]==p[arm][field]
    compact.review(cli,cls)


if __name__=="__main__":
    main()
