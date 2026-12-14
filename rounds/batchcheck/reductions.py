"""Compare complete suites and pin all shared measurements from the preceding release."""
import json
import subprocess
import sys
from collections import Counter
from contextlib import chdir
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"spectrum"))
from review import core,suite,verify

SUITES={"indexed":("regions/indexsum/fixtures.py",101),"multi":("regions/multitotal/fixtures.py",70),
        "effects":("regions/multitotal/effects.py",14),"totals":("regions/signedtotals/fixtures.py",119),
        "filter":("regions/filterpath/fixtures.py",200),"fences":("regions/filterpath/effects.py",13),
        "tail":("signedtail/fixtures.py",352),"app":("language/examples.py",146),
        "chain":("charges/fixtures.py",133)}


def proof(files,names):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    code="\n".join((HERE.parent/(n+".lean")).read_text() for n in files)
    checked=subprocess.check_output(["lean","-DwarningAsError=true","--stdin"],input=code,text=True)
    assert "sorryAx" not in checked and all("'"+key+"'" in checked for key in names)


def gate(path,prior,revs,cases,others=None):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    def read(name):
        return json.loads((path/(name+".json")).read_text())
    a=read("one")
    pins,machine=a["revisions"],a["machine"]
    assert [pins[k]["commit"] for k in "AB"]==revs
    aa=read("control")
    assert aa["machine"]==machine and aa["source"]==a["source"]
    assert aa["samples"][0]==a["samples"][0] and not verify(aa)
    assert aa["revisions"]["A"]==aa["revisions"]["B"]==pins["A"]
    _,focus=suite(path,"",path.name+"/fixtures.py",cases,pins,machine)
    for name,(src,n) in (SUITES|(others or {})).items():
        with chdir((HERE.parent/src).parent):
            row,delta=suite(path,name,src,n,pins,machine)
        old=read("../"+prior+"/"+("" if src==prior+"/fixtures.py" else name+"-")+"one")
        assert old["source"]==row["source"] and old["revisions"]["B"]==pins["A"]
        assert old["samples"][1]["vm"]==row["samples"][0]["vm"]
    lib=read("core")
    assert lib["revisions"]==pins and lib["machine"]==machine
    assert lib["abba"][0]==read("../"+prior+"/core")["abba"][1]
    print("core",Counter((k,y>x) for _,k,x,y in core.review(lib)))
    return focus
