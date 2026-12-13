"""Replay two controls, repeated comparisons, compiled controls, and Lean proofs."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import core
from measure import verify


def read(s):
    return json.loads((HERE/(s+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)/"Proof.lean"
        parts=[HERE.parent/"regions/Region.lean",HERE.parent/"regions/wide/Wide.lean",HERE/"Borrow.lean"]
        tmp.write_text("\n".join(f.read_text() for f in parts))
        out=subprocess.check_output(["lean","-DwarningAsError=true",tmp],text=True)
        assert "sorryAx" not in out and "Borrow.fused" in out and "Borrow.prefix_plan" in out
        print(*out.splitlines()[-2:],sep="\n")
    ref=read("signed-one")
    def suite(prefix,script,n,pins):
        data=read(prefix+"one")
        assert data==read(prefix+"two") and data["revisions"]==pins
        assert data["machine"]==ref["machine"] and len(data["samples"][0]["vm"])==n
        src=subprocess.check_output([sys.executable,"-c",
            "import sys,runpy;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",
            HERE.parent/script])
        assert hashlib.sha256(src).hexdigest()==data["source"]
        changes=verify(data)
        print(prefix,Counter((k,y>x) for _,k,x,y in changes))
        for f in ("gas","steps","builtin.range_check_builtin","holes"):
            worst=max(((y-x,n,x,y) for n,k,x,y in changes if k==f and y>x),default=None)
            if worst:
                print(f,worst)
        return changes
    for name,commit in [("previous-","f8bc09b8fd32a6452fe9d41485df1f833f7223a9"),
                        ("signed-","50cf47d0d31d64ff3283dbb06cdf17e0cd182866")]:
        data=read(name+"one")
        pins=data["revisions"]
        assert pins["B"]==ref["revisions"]["B"]
        assert pins["A"]["commit"]==commit and pins["B"]["commit"]=="959ac5e483370479c14294e9f324c02d93bff2ac"
        ctrl=read(name+"control")
        assert ctrl["source"]==data["source"] and not verify(ctrl)
        assert ctrl["samples"][0]==data["samples"][0] and ctrl["machine"]==data["machine"]
        assert ctrl["revisions"]["A"]==ctrl["revisions"]["B"]==pins["A"]
        changes=suite(name,"converted/fixtures.py",420,pins)
        stats=Counter((k,y>x) for n,k,x,y in changes)
        assert not stats["gas",True]
        assert stats["gas",False]==(408 if name=="previous-" else 270)
        mixed=suite("mixed-"+name,"regions/debits/fixtures.py",69,pins)
        if name=="signed-":
            assert all("::converted_" in n for n,_,_,_ in mixed)
            for key,gas in [("converted_words",9620),("converted_failure",4010)]:
                assert ("cases::cases::"+key,"gas",gas+100,gas) in mixed
        else:
            assert not any("::converted_" in n and k=="gas" for n,k,x,y in mixed)
        for trial in (name,"mixed-"+name):
            assert read(trial+"one")["samples"][1]==read(trial.replace("previous","signed")+"one")["samples"][1]
    assert not suite("app-","language/examples.py",146,ref["revisions"])
    lib=read("core")
    assert lib["revisions"]==ref["revisions"] and lib["machine"]==ref["machine"]
    assert not core.review(lib)


if __name__=="__main__":
    main()
