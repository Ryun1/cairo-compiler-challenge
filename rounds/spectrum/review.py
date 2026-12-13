"""Review combined releases, including transitive counter equality at the common revision."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import core
from measure import verify

COMM="dd1a93fa703cbbdfbbc4e12f88efc3a671bd2f91"
EARLY="f8bc09b8fd32a6452fe9d41485df1f833f7223a9"
PIN="c06331688d5c1b677c9b4969c330dbb34461ab03"
SUITES={"language":("language/examples.py",146), "signed":("signed/fixtures.py",318),
        "joins":("signedjoins/fixtures.py",185),"mul":("signedmul/fixtures.py",287),
        "wide":("wideproduct/fixtures.py",221),"converted":("converted/fixtures.py",420),
        "indexed":("regions/indexsum/fixtures.py",101),"advance":("regions/advance/applications.py",46)}


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def suite(root,prefix,src,count,pins,machine):
    first,second=[json.loads((root/((prefix+"-" if prefix else "")+i+".json")).read_text()) for i in ("one","two")]
    assert first==second and first["machine"]==machine and first["revisions"]==pins
    assert len(first["samples"][0]["vm"])==count
    code=subprocess.check_output([sys.executable,"-c",
        "import sys,runpy;sys.stdout.write(runpy.run_path(sys.argv[1])['source']())",HERE.parent/src])
    assert first["source"]==hashlib.sha256(code).hexdigest()
    delta=verify(first)
    print(prefix,Counter((k,y>x) for _,k,x,y in delta))
    for f in ("steps","gas","holes","builtin.range_check_builtin"):
        worse=[(y-x,n,x,y) for n,k,x,y in delta if k==f and y>x]
        if worse:
            print(f,max(worse))
    return first,delta


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    ref=read("language-one")
    machine=ref["machine"]
    pins=ref["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[COMM,PIN]
    earlier=read("earlier-language-one")["revisions"]
    assert earlier["A"]["commit"]==EARLY and earlier["B"]==pins["B"]
    for name,(src,count) in SUITES.items():
        data,delta=suite(HERE,name,src,count,pins,machine)
        if name=="language":
            assert {n.split("::")[-1] for n,*_ in delta}=={"indexed_8","indexed_32","indexed_96"}
            for d in [data["samples"][0],data["samples"][1]]:
                for prefix in ("cases::","cairo_level_tests::"):
                    rows=[row for n,row in d["vm"].items() if n.startswith(prefix)]
                    print(prefix,d["arm"],len(rows),*[sum(r.get(f,0) for r in rows)
                        for f in ("steps","holes","gas","builtin.range_check_builtin")])
        if name in ("language","wide","indexed","converted"):
            original,changes=suite(HERE,"earlier-"+name,src,count,earlier,machine)
            assert original["samples"][1]==data["samples"][1]
            if name in ("language","converted"):
                other=read("../commerce/"+name+"-one")
                assert original["samples"][0]==other["samples"][0]
                assert data["samples"][0]["vm"]==other["samples"][1]["vm"]
            if name=="converted":
                assert not any(y>x for n,k,x,y in changes if k=="gas")
    lib=read("core")
    assert lib["machine"]==machine and lib["revisions"]==pins
    print("core",Counter((k,y>x) for n,k,x,y in core.review(lib)))


if __name__=="__main__":
    check()
