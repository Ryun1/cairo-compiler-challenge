"""Check signed products and the optional i128 extension on the same terms."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import core
from measure import verify

JOIN="96339fde88c6ddbfce0eeec9965bb83935c151fb"
MUL="1acfaf9f2a4b39681c99a999e3ae20f68d51fefe"


def check(wide=None):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    root=HERE.parent/"wideproduct" if wide else HERE
    parts=[HERE.parent/"signed/Signed.lean", HERE/"Product.lean"]
    if wide:
        parts.append(root/"Magnitude.lean")
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)/"Proof.lean"
        tmp.write_text("\n".join(p.read_text() for p in parts))
        out=subprocess.check_output(["lean","-DwarningAsError=true",tmp],text=True)
        assert "sorryAx" not in out and "Signed.multiply" in out and "Signed.least" in out
        if wide:
            assert "Signed.eliminate" in out
        print(out.strip())

    def read(name):
        return json.loads((root/(name+".json")).read_text())
    ref=read("one")
    pins=ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==([MUL,wide] if wide else [JOIN,MUL])
    ctrl=read("control")
    assert ctrl["source"]==ref["source"] and not verify(ctrl)
    assert ctrl["samples"][0]==ref["samples"][0] and ctrl["machine"]==ref["machine"]
    assert ctrl["revisions"]["A"]==ctrl["revisions"]["B"]==pins["A"]

    def suite(prefix,src,n):
        d=read(prefix+"one")
        assert d==read(prefix+"two") and d["machine"]==ref["machine"]
        assert d["revisions"]==pins and len(d["samples"][0]["vm"])==n
        code=subprocess.check_output([sys.executable,"-c",
            "import sys,runpy;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",src])
        assert d["source"]==hashlib.sha256(code).hexdigest()
        changes=verify(d)
        print(prefix,Counter((k,y>x) for _,k,x,y in changes))
        print("increases",[row for row in changes if row[3]>row[2]][:8])
        return changes

    changes=suite("",root/"fixtures.py",221 if wide else 287)
    if wide:
        assert ("cases::cases::portfolio_256","steps",34945,7972) in changes
        suite("mul-",HERE/"fixtures.py",287)
    else:
        assert ("cases::cases::weighted_256","steps",18986,9506) in changes
        assert all(y<x for _,_,x,y in changes)
        assert sum(1 for _,k,x,y in changes if k=="gas")==217
    assert not suite("signed-",HERE.parent/"signed/fixtures.py",318)
    assert not suite("joins-",HERE.parent/"signedjoins/fixtures.py",185)
    assert not suite("app-",HERE.parent/"language/examples.py",146)
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==ref["machine"]
    assert not core.review(lib)


if __name__=="__main__":
    check()
