"""Check direct and wrapped product returns and compatibility with prior workloads."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import suite, core, verify


def read(n):
    return json.loads((HERE/(n+".json")).read_text())


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    with tempfile.TemporaryDirectory() as folder:
        src=Path(folder)/"Proof.lean"
        parts=["signed/Signed.lean","signedmul/Product.lean","wideproduct/Magnitude.lean","signedtail/Tail.lean"]
        src.write_text("\n".join((HERE.parent/f).read_text() for f in parts))
        proof=subprocess.check_output(["lean","-DwarningAsError=true",src],text=True)
        assert "sorryAx" not in proof and "SignedTail.direct" in proof
        print(proof.splitlines()[-1])
    ref=read("one")
    m,p=ref["machine"],ref["revisions"]
    assert [p[k]["commit"] for k in "AB"]==["c06331688d5c1b677c9b4969c330dbb34461ab03",
                                            "d0e29dc13a82bcde374699418b70b1f62e36e7a5"]
    aa=read("control")
    assert aa["machine"]==m and aa["source"]==ref["source"]
    assert aa["samples"][0]==ref["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==p["A"]
    def check(name,script,count):
        return suite(HERE,name,script,count,p,m)[1]
    delta=check("","signedtail/fixtures.py",352)
    assert ("cases::cases::series_256","steps",20273,7205) in delta
    assert all("::observe_" not in n and "tail_u64_u64" not in n for n,_,_,_ in delta)
    for name,script,count in [("wide","wideproduct/fixtures.py",221),("mul","signedmul/fixtures.py",287),
                              ("signed","signed/fixtures.py",318),("joins","signedjoins/fixtures.py",185),
                              ("verified-app","language/examples.py",146)]:
        changes=check(name,script,count)
        if name=="mul":
            assert len({n for n,*_ in changes})==8
            assert all("_dot_32_128_1" in n and b<a for n,_,a,b in changes)
        else:
            assert not changes
    lib=read("core")
    assert lib["machine"]==m and lib["revisions"]==p
    assert not core.review(lib)


if __name__=="__main__":
    main()
