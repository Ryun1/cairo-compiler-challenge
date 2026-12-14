from collections import Counter
from contextlib import chdir
import json
from pathlib import Path
import runpy
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import runtime
ref=runpy.run_path(str(HERE.parent/"spectrum/review.py"))
check_suite,verify=ref["suite"],ref["verify"]
SUITES={
    "":("branchsum/fixtures.py",1687,None),
    "app":("language/examples.py",146,"app"),
    "guards":("orderjoins/fixtures.py",1610,"selection"),
    "signed":("relation/fixtures.py",564,"signed"),
    "unsigned":("relations/fixtures.py",45,"unsigned"),
    "bounds":("signedjoins/fixtures.py",185,"joins"),
    "balances":("balanceplan/fixtures.py",405,"balances"),
    "tied":("ordermeet/fixtures.py",1927,"tied"),
    "amounts":("correlated/fixtures.py",1450,"ledger"),
}


def read(s):
    return json.loads((HERE/(s+".json")).read_text())


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    subprocess.run(["lean",HERE/"Parallel.lean"],check=True)
    row=read("one")
    pins=row["revisions"]
    assert [pins[k]["commit"] for k in "AB"]==[runtime.LEFT[1],runtime.RIGHT[1]]
    control=read("control")
    assert control["machine"]==row["machine"] and control["source"]==row["source"]
    assert control["revisions"]["A"]==control["revisions"]["B"]==pins["A"]
    assert not verify(control) and control["samples"][0]==row["samples"][0]
    for key,(src,size,prior) in SUITES.items():
        with chdir((HERE.parent/src).parent):
            data,delta=check_suite(HERE,key,src,size,pins,row["machine"])
        if prior:
            refrow=read("../equinox/"+prior+"-one")
            assert refrow["revisions"]["B"]==pins["A"]
            assert refrow["source"]==data["source"]
            assert refrow["samples"][1]["vm"]==data["samples"][0]["vm"]
        else:
            print(Counter((n.split("::")[-1].split("_")[1],y>x) for n,k,x,y in delta if k=="steps"))
            for name,val in data["samples"][0]["vm"].items():
                if name.endswith("ledger_256"):
                    print(name,val,data["samples"][1]["vm"][name])
    core=read("core")
    assert core["revisions"]==pins and core["machine"]==row["machine"]
    assert core["abba"][0]==read("../equinox/core")["abba"][1]
    print("core",len(ref["core"].review(core)))
    same=runtime.main(right=runtime.LEFT,folder=HERE/"same")
    assert all(a==b for _,_,a,b in same)
    rows=runtime.main()
    assert [r[:3] for r in same]==[r[:3] for r in rows]


if __name__=="__main__":
    check()
