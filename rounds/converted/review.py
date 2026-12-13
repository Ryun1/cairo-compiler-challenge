"""Validate the original change point, the new compiler and the proof."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import fixtures
import core

HERE=fixtures.HERE
verify=fixtures.bench.verify


def proof():
    parts=[HERE.parent/"regions/Region.lean",HERE.parent/"regions/wide/Wide.lean",HERE/"Difference.lean"]
    with tempfile.TemporaryDirectory() as f:
        tmp=Path(f)/"Proof.lean"
        tmp.write_text("\n".join(p.read_text() for p in parts))
        result=subprocess.check_output(["lean","-DwarningAsError=true",tmp],text=True)
        assert "sorryAx" not in result and "Difference.exact" in result
        print(result.splitlines()[-1])


def read(s):
    return json.loads((HERE/(s+".json")).read_text())


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    proof()
    d=read("one")
    pins=d["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[
        "bf7ad4e657962b4b6c74d9e373f8b7b2bc9a6439","b1b9f621e7cb3b8b12d0b8f2c7a13a5c6d830c75"]
    def suite(prefix,script,n):
        data=read(prefix+"one")
        assert data==read(prefix+"two")
        assert data["machine"]==d["machine"]
        assert len(data["samples"][0]["vm"])==n
        src=subprocess.check_output([sys.executable,"-c",
            "import sys,runpy;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",
            HERE.parent/script])
        assert hashlib.sha256(src).hexdigest()==data["source"]
        if prefix=="trigger-":
            assert [data["revisions"][k]["commit"] for k in "AB"]==[
                "7778a7e5cd35ddd872431785164429f0a9b59a9e","e30c07e3c3ed2030d4c8e56f7342ac3b55a16166"]
        else:
            assert data["revisions"]==pins
        return verify(data)
    changes=suite("","converted/fixtures.py",420)
    ctrl=read("control")
    assert ctrl["source"]==d["source"] and not verify(ctrl)
    assert ctrl["samples"][0]==d["samples"][0] and ctrl["machine"]==d["machine"]
    assert ctrl["revisions"]["A"]==ctrl["revisions"]["B"]==pins["A"]
    assert not suite("app-","language/examples.py",146)
    coredata=read("core")
    assert coredata["revisions"]==pins and coredata["machine"]==d["machine"]
    assert not core.review(coredata)
    before=suite("trigger-","regions/debits/fixtures.py",69)
    after=suite("fix-","regions/debits/fixtures.py",69)
    for name,x in (("converted_words",9620),("converted_failure",4010)):
        assert ("cases::cases::"+name,"gas",x,x+800) in before
        assert ("cases::cases::"+name,"gas",x+800,x+100) in after
    assert all("::converted_" in n for n,_,_,_ in after)
    stats=Counter((k,y>x) for n,k,x,y in changes)
    assert stats["gas",False]==360 and not stats["gas",True]
    assert all(n.split("::")[-1].startswith(("early_","limit_")) for n,k,x,y in changes
               if k=="steps" and y>x)
    print(stats)
    print("worst steps",max((y-x,n,x,y) for n,k,x,y in changes if k=="steps"))
    print("converted",after)


if __name__=="__main__":
    main()
